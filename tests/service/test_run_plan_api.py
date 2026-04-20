from fastapi.testclient import TestClient

from modules.orchestration.api.api import app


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
