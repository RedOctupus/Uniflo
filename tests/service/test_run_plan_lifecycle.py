import pytest

from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.run.engine import RunEngine
from shared.schemas.run import RunStage, RunState


@pytest.fixture
def run_engine(tmp_path):
    return RunEngine(RunStore(db_path=tmp_path / "run_lifecycle.db"))


def test_create_run_for_task_reaches_confirmation_state(run_engine):
    result = run_engine.create_run_for_task(
        "Plan a backend-only verification loop",
        owner_id="default_user",
        source="chat",
    )

    run = result["run"]
    plan = result["plan"]

    assert run.state.value == "awaiting_confirmation"
    assert run.stage.value == "confirm"
    assert plan.run_id == run.run_id
    assert plan.status.value == "awaiting_confirmation"


def test_illegal_run_transition_is_rejected(run_engine):
    run = run_engine.create_run(entry_type="test", goal="illegal transition")

    with pytest.raises(ValueError):
        run_engine._transition_run(  # noqa: SLF001 - direct transition table test
            run,
            RunState.completed,
            RunStage.done,
        )


def test_create_run_for_task_emits_initial_events(run_engine):
    result = run_engine.create_run_for_task("Create a small plan")
    events = run_engine.get_run_events(result["run"].run_id)

    event_types = [event["event_type"] for event in events]
    assert "run.created" in event_types
    assert "message.received" in event_types
    assert "plan.created" in event_types
    assert [event["seq"] for event in events] == sorted(event["seq"] for event in events)
