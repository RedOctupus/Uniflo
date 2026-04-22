import pytest
import sqlite3

from modules.audit_trace.store.run_store import RunStore
from shared.schemas.run import (
    ArtifactRef,
    ArtifactType,
    AuditRelationRef,
    AuditRelationType,
    ExecutionBridgeFailureCategory,
    Plan,
    PlanStatus,
    PlanStep,
    ReferenceStatus,
    Run,
    RunEventType,
    RunStage,
    RunState,
    Shareability,
    SharedContext,
    SkillSelectionFailureCategory,
)


@pytest.fixture
def run_store(tmp_path):
    return RunStore(db_path=tmp_path / "run_plan_event.db")


def test_plan_persistence_latest_lookup_and_supersession(run_store):
    plan_1 = Plan(
        plan_id="plan_1",
        run_id="run_1",
        version=1,
        status=PlanStatus.awaiting_confirmation,
        summary="First plan",
        steps=[PlanStep(step_id="step_1", title="First")],
    )
    plan_2 = Plan(
        plan_id="plan_2",
        run_id="run_1",
        version=2,
        status=PlanStatus.awaiting_confirmation,
        summary="Second plan",
        steps=[PlanStep(step_id="step_1", title="Second")],
        supersedes_plan_id="plan_1",
    )

    run_store.save_plan(plan_1)
    run_store.save_plan(plan_2)
    run_store.supersede_plan("plan_1", "plan_2")

    fetched = run_store.get_plan("plan_1")
    latest = run_store.get_latest_plan("run_1")

    assert fetched is not None
    assert fetched.status == PlanStatus.superseded
    assert fetched.superseded_by_plan_id == "plan_2"
    assert latest is not None
    assert latest.plan_id == "plan_2"


def test_run_event_sequence_is_monotonic_per_run(run_store):
    first = run_store.append_run_event(
        "evt_1",
        "run_1",
        RunEventType.run_created.value,
        {"safe": True},
    )
    second = run_store.append_run_event(
        "evt_2",
        "run_1",
        RunEventType.plan_created.value,
        {"plan_id": "plan_1"},
    )

    events = run_store.list_run_events("run_1")

    assert first["seq"] == 1
    assert second["seq"] == 2
    assert [event["seq"] for event in events] == [1, 2]


def test_run_event_sequence_conflict_is_rejected(run_store):
    run_store.append_run_event(
        "evt_1",
        "run_1",
        RunEventType.run_created.value,
        {},
        seq=1,
    )

    with pytest.raises(ValueError):
        run_store.append_run_event(
            "evt_2",
            "run_1",
            RunEventType.plan_created.value,
            {},
            seq=1,
        )


def test_minimal_relation_refs_are_queryable(run_store):
    relation = AuditRelationRef(
        relation_id="rel_1",
        run_id="run_1",
        from_type="run",
        from_id="run_1",
        to_type="plan",
        to_id="plan_1",
        relation_type=AuditRelationType.has_plan,
    )

    run_store.save_audit_relation_ref(relation)

    refs = run_store.list_audit_relation_refs("run_1")
    assert len(refs) == 1
    assert refs[0].relation_type == AuditRelationType.has_plan


def test_execution_event_payload_round_trips_with_additive_fields(run_store):
    event = run_store.append_run_event(
        "evt_exec_1",
        "run_1",
        RunEventType.execution_step_failed.value,
        {
            "plan_id": "plan_1",
            "plan_version": 2,
            "step_id": "exec_step_1",
            "plan_step_id": "step_1",
            "step_title": "Execute approved step",
            "failure_category": ExecutionBridgeFailureCategory.runtime_failure.value,
            "reason_summary": "Skill execution failed safely.",
            "artifact_ids": ["art_result_1"],
            "result_summary": {"status": "failed"},
        },
    )

    events = run_store.list_run_events("run_1")

    assert event["seq"] == 1
    assert len(events) == 1
    assert events[0]["event_type"] == RunEventType.execution_step_failed.value
    assert events[0]["payload"] == {
        "plan_id": "plan_1",
        "plan_version": 2,
        "step_id": "exec_step_1",
        "plan_step_id": "step_1",
        "step_title": "Execute approved step",
        "failure_category": ExecutionBridgeFailureCategory.runtime_failure.value,
        "reason_summary": "Skill execution failed safely.",
        "artifact_ids": ["art_result_1"],
        "result_summary": {"status": "failed"},
    }


def test_skill_selection_event_payload_round_trips_with_bounded_fields(run_store):
    event = run_store.append_run_event(
        "evt_select_1",
        "run_1",
        RunEventType.skill_selection_failed.value,
        {
            "plan_id": "plan_1",
            "plan_version": 2,
            "failure_category": SkillSelectionFailureCategory.ambiguous_skill_match.value,
            "reason_summary": "Two executable local skills matched the same intent.",
            "candidate_summaries": [
                {
                    "skill_id": "skill.alpha",
                    "score": 0.92,
                    "executable": True,
                    "reason_summary": "Matches travel booking intent.",
                },
                {
                    "skill_id": "skill.beta",
                    "score": 0.91,
                    "executable": True,
                    "reason_summary": "Matches the same booking scope.",
                },
            ],
            "relation_ref_ids": [],
        },
    )

    events = run_store.list_run_events("run_1")

    assert event["seq"] == 1
    assert len(events) == 1
    assert events[0]["event_type"] == RunEventType.skill_selection_failed.value
    assert events[0]["payload"]["failure_category"] == (
        SkillSelectionFailureCategory.ambiguous_skill_match.value
    )
    assert events[0]["payload"]["candidate_summaries"][0]["skill_id"] == "skill.alpha"


def test_legacy_event_decoding_remains_compatible(run_store):
    run_store.append_run_event(
        "evt_legacy",
        "run_legacy",
        RunEventType.plan_created.value,
        {"plan_id": "plan_legacy"},
    )

    events = run_store.list_run_events("run_legacy")

    assert len(events) == 1
    assert events[0]["event_type"] == RunEventType.plan_created.value
    assert events[0]["payload"] == {"plan_id": "plan_legacy"}
    assert events[0]["visibility"] == "audit"


def test_legacy_runs_gain_second_level_skill_column_compatibly(tmp_path):
    db_path = tmp_path / "legacy_run_plan_event.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        create table runs (
            run_id text primary key,
            entry_type text not null,
            user_id text,
            source_job_id text,
            goal text,
            status text not null,
            stage text not null,
            shared_context_json text not null default '{}',
            result_summary_json text,
            artifact_refs_json text not null default '[]',
            started_at text,
            updated_at text,
            finished_at text
        )
        """
    )
    conn.commit()
    conn.close()

    run_store = RunStore(db_path=db_path)
    run = Run(
        run_id="run_legacy",
        entry_type="chat",
        second_level_skill_id="skill.booking",
        goal="Book a hotel in Shanghai",
        status=RunState.waiting_input,
        stage=RunStage.plan_build,
        shared_context=SharedContext(goal="Book a hotel in Shanghai"),
    )

    run_store.create_run(run)
    fetched = run_store.get_run("run_legacy")

    assert fetched is not None
    assert fetched.second_level_skill_id == "skill.booking"


def test_artifact_and_relation_refs_support_execution_bridge_metadata(run_store):
    artifact = ArtifactRef(
        artifact_id="art_result_1",
        run_id="run_1",
        artifact_type=ArtifactType.result,
        title="Execution result summary",
        content_ref="artifact://run_1/result_summary",
        shareability=Shareability.shareable_summary,
        status=ReferenceStatus.available,
    )
    relation = AuditRelationRef(
        relation_id="rel_exec_1",
        run_id="run_1",
        from_type="run",
        from_id="run_1",
        to_type="artifact",
        to_id="art_result_1",
        relation_type=AuditRelationType.produced_artifact,
    )

    run_store.save_artifact_ref(artifact)
    run_store.save_audit_relation_ref(relation)

    artifact_refs = run_store.list_artifact_refs("run_1")
    relation_refs = run_store.list_audit_relation_refs("run_1")

    assert len(artifact_refs) == 1
    assert artifact_refs[0].artifact_type == ArtifactType.result
    assert artifact_refs[0].shareability == Shareability.shareable_summary
    assert len(relation_refs) == 1
    assert relation_refs[0].relation_type == AuditRelationType.produced_artifact


def test_skill_binding_relation_refs_and_run_updates_remain_compatible(run_store):
    run = Run(
        run_id="run_bind_1",
        entry_type="chat",
        goal="Draft a visa checklist",
        status=RunState.waiting_input,
        stage=RunStage.plan_build,
        shared_context=SharedContext(goal="Draft a visa checklist"),
    )
    relation = AuditRelationRef(
        relation_id="rel_skill_1",
        run_id="run_bind_1",
        from_type="run",
        from_id="run_bind_1",
        to_type="skill",
        to_id="skill.visa_assistant",
        relation_type=AuditRelationType.uses_skill,
    )

    run_store.create_run(run)
    run.second_level_skill_id = "skill.visa_assistant"
    run_store.update_run(run)
    run_store.save_audit_relation_ref(relation)

    fetched = run_store.get_run("run_bind_1")
    relation_refs = run_store.list_audit_relation_refs("run_bind_1")

    assert fetched is not None
    assert fetched.second_level_skill_id == "skill.visa_assistant"
    assert len(relation_refs) == 1
    assert relation_refs[0].relation_type == AuditRelationType.uses_skill
    assert relation_refs[0].to_id == "skill.visa_assistant"
