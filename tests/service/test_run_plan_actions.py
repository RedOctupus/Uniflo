import pytest

from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.run.engine import RunEngine
from shared.schemas.run import (
    PlanAction,
    PlanActionRequest,
    PlanStatus,
    RunEventType,
)


def _engine(tmp_path):
    return RunEngine(RunStore(tmp_path / "runs.db"))


def _create_run_and_plan(engine: RunEngine):
    result = engine.create_run_for_task(
        "Prepare a backend-first plan action test", session_id="session_actions"
    )
    return result["run"], result["plan"]


def _request(run_id: str, plan_id: str, version: int, action: PlanAction, reason=None):
    return PlanActionRequest(
        run_id=run_id,
        plan_id=plan_id,
        version=version,
        action=action,
        reason=reason,
        requested_by="tester",
    )


def test_approve_marks_plan_and_hands_run_to_execution(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    result = engine.apply_plan_action(
        _request(run.run_id, plan.plan_id, plan.version, PlanAction.approve)
    )

    assert result["plan"].status == PlanStatus.approved
    assert result["run"].state == "running"
    assert result["run"].stage == "execute"
    assert result["event"]["event_type"] == RunEventType.plan_approved.value

    events = engine.get_run_events(run.run_id)
    event_types = [event["event_type"] for event in events]
    assert RunEventType.plan_action_requested.value in event_types
    assert RunEventType.plan_approved.value in event_types


def test_reject_marks_plan_cancelled_run_and_records_reason_summary(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    result = engine.apply_plan_action(
        _request(
            run.run_id,
            plan.plan_id,
            plan.version,
            PlanAction.reject,
            reason="  Not the right direction. Please stop.  ",
        )
    )

    assert result["plan"].status == PlanStatus.rejected
    assert result["run"].state == "cancelled"
    assert result["run"].stage == "complete"
    assert result["event"]["event_type"] == RunEventType.plan_rejected.value

    rejected_event = [
        event
        for event in engine.get_run_events(run.run_id)
        if event["event_type"] == RunEventType.plan_rejected.value
    ][0]
    assert rejected_event["payload"]["reason_summary"] == (
        "Not the right direction. Please stop."
    )


def test_replan_supersedes_old_plan_and_returns_new_awaiting_plan(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    result = engine.apply_plan_action(
        _request(
            run.run_id,
            plan.plan_id,
            plan.version,
            PlanAction.replan,
            reason="Add API verification details",
        )
    )

    old_plan = engine.store.get_plan(plan.plan_id)
    assert old_plan is not None
    assert old_plan.status == PlanStatus.superseded
    assert old_plan.superseded_by_plan_id == result["plan"].plan_id
    assert result["plan"].version == plan.version + 1
    assert result["plan"].supersedes_plan_id == plan.plan_id
    assert result["plan"].status == PlanStatus.awaiting_confirmation
    assert result["run"].state == "awaiting_confirmation"
    assert result["run"].stage == "confirm"
    assert result["event"]["event_type"] == RunEventType.plan_replanned.value


def test_plan_action_rejects_stale_version_without_mutation(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    with pytest.raises(ValueError, match="stale plan version"):
        engine.apply_plan_action(
            _request(run.run_id, plan.plan_id, plan.version + 1, PlanAction.approve)
        )

    stored_plan = engine.store.get_plan(plan.plan_id)
    assert stored_plan is not None
    assert stored_plan.status == PlanStatus.awaiting_confirmation
    assert RunEventType.plan_action_requested.value not in [
        event["event_type"] for event in engine.get_run_events(run.run_id)
    ]


def test_plan_action_rejects_mismatched_run_and_plan_without_mutation(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)
    other_run, _ = _create_run_and_plan(engine)

    with pytest.raises(ValueError, match="plan_id does not belong to run_id"):
        engine.apply_plan_action(
            _request(other_run.run_id, plan.plan_id, plan.version, PlanAction.approve)
        )

    stored_plan = engine.store.get_plan(plan.plan_id)
    assert stored_plan is not None
    assert stored_plan.status == PlanStatus.awaiting_confirmation


def test_duplicate_plan_action_returns_conflict_without_second_mutation(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)
    engine.apply_plan_action(
        _request(run.run_id, plan.plan_id, plan.version, PlanAction.approve)
    )
    event_count = len(engine.get_run_events(run.run_id))

    with pytest.raises(ValueError, match="not valid for status approved"):
        engine.apply_plan_action(
            _request(run.run_id, plan.plan_id, plan.version, PlanAction.approve)
        )

    assert len(engine.get_run_events(run.run_id)) == event_count


def test_edit_action_is_explicitly_deferred_without_mutation(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    with pytest.raises(NotImplementedError, match="deferred"):
        engine.apply_plan_action(
            _request(run.run_id, plan.plan_id, plan.version, PlanAction.edit)
        )

    stored_plan = engine.store.get_plan(plan.plan_id)
    stored_run = engine.get_run(run.run_id)
    assert stored_plan is not None
    assert stored_run is not None
    assert stored_plan.status == PlanStatus.awaiting_confirmation
    assert stored_run.status.value == "waiting_input"
