from fastapi.testclient import TestClient

from modules.orchestration.api.api import app


def _create_run(client: TestClient, task: str = "Create a backend-first plan"):
    response = client.post(
        "/api/runs",
        json={
            "task": task,
            "session_id": "session_api_action",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert response.status_code == 200
    return response.json()


def test_create_run_with_plan_api_returns_contract_shapes():
    client = TestClient(app)

    response = client.post(
        "/api/runs",
        json={
            "task": "Create a backend-first verification plan",
            "session_id": "session_api_1",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )

    assert response.status_code == 200
    data = response.json()

    assert data["ok"] is True
    assert data["run"]["run_id"].startswith("run_")
    assert data["run"]["session_id"] == "session_api_1"
    assert data["run"]["state"] == "awaiting_confirmation"
    assert data["run"]["stage"] == "confirm"
    assert data["plan"]["plan_id"].startswith("plan_")
    assert data["plan"]["run_id"] == data["run"]["run_id"]
    assert data["plan"]["status"] == "awaiting_confirmation"
    assert data["plan"]["steps"]


def test_create_run_with_plan_api_rejects_empty_task():
    client = TestClient(app)

    response = client.post("/api/runs", json={"task": "   "})

    assert response.status_code == 400


def test_plan_action_api_approve_returns_action_event_summary():
    client = TestClient(app)
    created = _create_run(client, "Approve this plan through the API")
    run_id = created["run"]["run_id"]
    plan = created["plan"]

    response = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={
            "plan_id": plan["plan_id"],
            "version": plan["version"],
            "action": "approve",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["run"]["state"] == "running"
    assert data["run"]["stage"] == "execute"
    assert data["plan"]["status"] == "approved"
    assert data["event"]["event_id"].startswith("evt_")
    assert data["event"]["event_type"] == "plan.approved"
    assert data["event"]["seq"] > 0
    assert data["event"]["visibility"] == "audit"


def test_plan_action_api_reject_cancels_run_and_keeps_safe_summary():
    client = TestClient(app)
    created = _create_run(client, "Reject this plan through the API")
    run_id = created["run"]["run_id"]
    plan = created["plan"]

    response = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={
            "plan_id": plan["plan_id"],
            "version": plan["version"],
            "action": "reject",
            "reason": "  Not useful for this task. Stop safely.  ",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["run"]["state"] == "cancelled"
    assert data["run"]["stage"] == "complete"
    assert data["plan"]["status"] == "rejected"
    assert data["event"]["event_type"] == "plan.rejected"


def test_plan_action_api_replan_returns_new_awaiting_plan():
    client = TestClient(app)
    created = _create_run(client, "Replan this task through the API")
    run_id = created["run"]["run_id"]
    plan = created["plan"]

    response = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={
            "plan_id": plan["plan_id"],
            "version": plan["version"],
            "action": "replan",
            "reason": "Add explicit API validation before execution.",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["run"]["state"] == "awaiting_confirmation"
    assert data["run"]["stage"] == "confirm"
    assert data["plan"]["plan_id"] != plan["plan_id"]
    assert data["plan"]["version"] == plan["version"] + 1
    assert data["plan"]["status"] == "awaiting_confirmation"
    assert data["plan"]["supersedes_plan_id"] == plan["plan_id"]
    assert data["event"]["event_type"] == "plan.replanned"


def test_plan_action_api_edit_is_deferred():
    client = TestClient(app)
    created = _create_run(client, "Edit should remain deferred")
    run_id = created["run"]["run_id"]
    plan = created["plan"]

    response = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={
            "plan_id": plan["plan_id"],
            "version": plan["version"],
            "action": "edit",
            "reason": "Change the plan",
        },
    )

    assert response.status_code == 501
    assert "deferred" in response.json()["detail"]
