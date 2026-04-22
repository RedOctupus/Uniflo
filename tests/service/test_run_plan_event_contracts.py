import pytest

from shared.schemas.run import (
    ArtifactRef,
    ArtifactType,
    AuditRelationRef,
    AuditRelationType,
    P1RunStage,
    P1RunState,
    Plan,
    PlanAction,
    PlanActionRequest,
    PlannerFallbackReason,
    PlannerMode,
    PlanStatus,
    PlanStep,
    ReferenceStatus,
    RunEnvironment,
    RunEvent,
    RunEventType,
    RunEventVisibility,
    Shareability,
    SkillSelectionCandidateSummary,
    SkillSelectionEventPayload,
    SkillSelectionFailureCategory,
)


def test_p1_contract_objects_have_required_fields():
    plan = Plan(
        plan_id="plan_1",
        run_id="run_1",
        status=PlanStatus.awaiting_confirmation,
        summary="Plan summary",
        steps=[PlanStep(step_id="step_1", title="Understand request")],
    )
    event = RunEvent(
        event_id="evt_1",
        run_id="run_1",
        event_type=RunEventType.plan_created.value,
        stage=P1RunStage.plan.value,
        state=P1RunState.planning.value,
        seq=1,
        visibility=RunEventVisibility.audit,
    )
    environment = RunEnvironment(
        environment_id="env_1",
        run_id="run_1",
        permission_scope="workspace",
    )
    artifact = ArtifactRef(
        artifact_id="art_1",
        run_id="run_1",
        artifact_type=ArtifactType.plan,
        content_ref="artifact://plan_1",
        shareability=Shareability.private,
        status=ReferenceStatus.available,
    )
    relation = AuditRelationRef(
        relation_id="rel_1",
        run_id="run_1",
        from_type="run",
        from_id="run_1",
        to_type="plan",
        to_id="plan_1",
        relation_type=AuditRelationType.has_plan,
    )

    assert plan.confirmation_required is True
    assert plan.planner_mode is None
    assert event.seq == 1
    assert environment.permission_scope == "workspace"
    assert artifact.shareability == Shareability.private
    assert relation.visibility == RunEventVisibility.audit


def test_plan_action_edit_is_explicit_deferred_contract_value():
    request = PlanActionRequest(
        run_id="run_1",
        plan_id="plan_1",
        version=1,
        action=PlanAction.edit,
    )

    assert request.action == PlanAction.edit


def test_plan_supports_safe_planner_source_metadata():
    plan = Plan(
        plan_id="plan_meta",
        run_id="run_meta",
        status=PlanStatus.awaiting_confirmation,
        summary="Plan summary",
        steps=[PlanStep(step_id="step_1", title="Understand request")],
        planner_mode=PlannerMode.llm,
        planner_fallback_reason=PlannerFallbackReason.model_error,
    )

    assert plan.planner_mode == PlannerMode.llm
    assert plan.planner_fallback_reason == PlannerFallbackReason.model_error


def test_contract_enums_reject_unsupported_deferred_domains():
    with pytest.raises(ValueError):
        P1RunState("market")
    with pytest.raises(ValueError):
        PlanAction("publish")
    with pytest.raises(ValueError):
        AuditRelationType("scheduler_job")


def test_event_payload_uses_small_safe_reference_shape():
    event = RunEvent(
        event_id="evt_safe",
        run_id="run_1",
        event_type=RunEventType.message_received.value,
        seq=1,
        payload={"content_summary": "short user task"},
        visibility=RunEventVisibility.user,
    )

    assert "content_summary" in event.payload
    assert "token" not in event.model_dump_json()
    assert "/Users/" not in event.model_dump_json()


def test_selector_contracts_are_additive_and_bounded():
    payload = SkillSelectionEventPayload(
        plan_id="plan_1",
        plan_version=2,
        failure_category=SkillSelectionFailureCategory.unsupported_for_execution,
        reason_summary="Local skills cannot satisfy the current execution boundary.",
        candidate_summaries=[
            SkillSelectionCandidateSummary(
                skill_id="skill.travel_reader",
                score=0.67,
                executable=False,
                reason_summary="Requires unsupported browser automation.",
            )
        ],
    )
    event = RunEvent(
        event_id="evt_selector",
        run_id="run_1",
        event_type=RunEventType.skill_selection_failed.value,
        seq=2,
        payload=payload.model_dump(mode="json"),
        visibility=RunEventVisibility.audit,
    )

    assert payload.failure_category == (
        SkillSelectionFailureCategory.unsupported_for_execution
    )
    assert event.payload["candidate_summaries"][0]["skill_id"] == "skill.travel_reader"
    assert event.event_type == RunEventType.skill_selection_failed.value


def test_selector_failure_categories_reject_out_of_scope_values():
    with pytest.raises(ValueError):
        SkillSelectionFailureCategory("bridge_unavailable")
