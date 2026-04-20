import pytest

from modules.audit_trace.store.run_store import RunStore
from shared.schemas.run import (
    AuditRelationRef,
    AuditRelationType,
    Plan,
    PlanStatus,
    PlanStep,
    RunEventType,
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
