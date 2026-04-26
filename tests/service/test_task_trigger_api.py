from __future__ import annotations

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from modules.orchestration.api import api
from modules.orchestration.api.api import app
from shared.schemas.task_triggers import (
    RunDueTaskTriggersResult,
    TaskTrigger,
    TaskTriggerFailure,
    TaskTriggerFailureStage,
    TaskTriggerFireResult,
    TaskTriggerListResult,
    TaskTriggerResult,
    TaskTriggerRunStatus,
    TaskTriggerStatus,
    TaskTriggerType,
)


client = TestClient(app)


def _trigger(status: TaskTriggerStatus = TaskTriggerStatus.ACTIVE) -> TaskTrigger:
    return TaskTrigger(
        trigger_id="trg_api",
        user_id="user_api",
        asset_id="psa_api",
        trigger_type=TaskTriggerType.ONE_SHOT,
        schedule={"run_at": "2026-04-25T00:00:00Z"},
        timezone="UTC",
        input_values={"query": "Shanghai weather"},
        status=status,
        next_run_at=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
    )


def test_task_trigger_api_create_list_detail_and_lifecycle(monkeypatch):
    trigger = _trigger()
    calls = []

    monkeypatch.setattr(
        api.task_triggers_api,
        "create_task_trigger",
        lambda request: calls.append(("create", request)) or TaskTriggerResult(trigger=trigger),
    )
    monkeypatch.setattr(
        api.task_triggers_api,
        "list_task_triggers",
        lambda user_id: TaskTriggerListResult(items=[trigger]),
    )
    monkeypatch.setattr(
        api.task_triggers_api,
        "get_task_trigger",
        lambda trigger_id, user_id: TaskTriggerResult(trigger=trigger),
    )
    monkeypatch.setattr(
        api.task_triggers_api,
        "pause_task_trigger",
        lambda trigger_id, user_id: TaskTriggerResult(
            trigger=trigger.model_copy(update={"status": TaskTriggerStatus.PAUSED})
        ),
    )
    monkeypatch.setattr(
        api.task_triggers_api,
        "resume_task_trigger",
        lambda trigger_id, user_id: TaskTriggerResult(trigger=trigger),
    )
    monkeypatch.setattr(
        api.task_triggers_api,
        "disable_task_trigger",
        lambda trigger_id, user_id: TaskTriggerResult(
            trigger=trigger.model_copy(update={"status": TaskTriggerStatus.DISABLED})
        ),
    )
    monkeypatch.setattr(
        api.task_triggers_api,
        "delete_task_trigger",
        lambda trigger_id, user_id: TaskTriggerResult(trigger=trigger),
    )

    created = client.post(
        "/task-triggers",
        json={
            "user_id": "user_api",
            "asset_id": "psa_api",
            "trigger_type": "one_shot",
            "schedule": {"run_at": "2026-04-25T00:00:00Z"},
            "input_values": {"query": "Shanghai weather"},
        },
    )
    assert created.status_code == 200
    assert created.json()["trigger"]["trigger_id"] == "trg_api"
    assert calls[0][1]["asset_id"] == "psa_api"

    listed = client.get("/task-triggers/user_api")
    assert listed.status_code == 200
    assert listed.json()["items"][0]["trigger_id"] == "trg_api"

    detail = client.get("/task-triggers/user_api/trg_api")
    assert detail.status_code == 200
    assert detail.json()["trigger"]["input_values"]["query"] == "Shanghai weather"

    paused = client.post("/task-triggers/user_api/trg_api/pause")
    assert paused.json()["trigger"]["status"] == "paused"
    resumed = client.post("/task-triggers/user_api/trg_api/resume")
    assert resumed.json()["trigger"]["status"] == "active"
    disabled = client.post("/task-triggers/user_api/trg_api/disable")
    assert disabled.json()["trigger"]["status"] == "disabled"
    deleted = client.delete("/task-triggers/user_api/trg_api")
    assert deleted.json()["trigger"]["trigger_id"] == "trg_api"


def test_task_trigger_api_run_due_and_manual_fire(monkeypatch):
    fire = TaskTriggerFireResult(
        trigger_id="trg_api",
        status=TaskTriggerRunStatus.SUCCESS,
        run_id="run_api",
        result_summary={"provider": "open_meteo"},
        fired_at=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
    )

    async def fake_run_due(request):
        return RunDueTaskTriggersResult(
            now=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
            attempted=[fire],
        )

    async def fake_fire(trigger_id, user_id):
        return fire

    monkeypatch.setattr(api.task_triggers_api, "run_due_task_triggers", fake_run_due)
    monkeypatch.setattr(api.task_triggers_api, "fire_task_trigger", fake_fire)

    due = client.post("/task-triggers/run-due", json={"user_id": "user_api"})
    assert due.status_code == 200
    assert due.json()["attempted"][0]["run_id"] == "run_api"

    fired = client.post("/task-triggers/user_api/trg_api/fire")
    assert fired.status_code == 200
    assert fired.json()["result_summary"]["provider"] == "open_meteo"


def test_task_trigger_api_exposes_partial_evidence(monkeypatch):
    fire = TaskTriggerFireResult(
        trigger_id="trg_api",
        status=TaskTriggerRunStatus.PARTIAL,
        run_id="run_api_partial",
        result_summary={"provider": "open_meteo"},
        error={"error_code": "DOWNSTREAM_STEP_FAILED"},
        failed_step={"scope": "first_level", "status": "failed"},
        provider="open_meteo",
        source="second_level",
        downstream_statuses=[
            {"scope": "first_level", "status": "completed"},
            {"scope": "first_level", "status": "failed"},
        ],
        fired_at=datetime(2026, 4, 25, 0, 0, tzinfo=timezone.utc),
    )

    async def fake_fire(trigger_id, user_id):
        return fire

    monkeypatch.setattr(api.task_triggers_api, "fire_task_trigger", fake_fire)

    fired = client.post("/task-triggers/user_api/trg_api/fire")

    assert fired.status_code == 200
    payload = fired.json()
    assert payload["status"] == "partial"
    assert payload["failed_step"]["status"] == "failed"
    assert payload["provider"] == "open_meteo"
    assert payload["downstream_statuses"][1]["status"] == "failed"


def test_task_trigger_api_structured_failure(monkeypatch):
    monkeypatch.setattr(
        api.task_triggers_api,
        "get_task_trigger",
        lambda trigger_id, user_id: TaskTriggerFailure(
            stage=TaskTriggerFailureStage.TRIGGER_NOT_FOUND,
            error_code="TRIGGER_NOT_FOUND",
            message="missing",
            details={"trigger_id": trigger_id},
            recoverable=True,
        ),
    )

    response = client.get("/task-triggers/user_api/missing")

    assert response.status_code == 404
    assert response.json()["detail"]["error_code"] == "TRIGGER_NOT_FOUND"
