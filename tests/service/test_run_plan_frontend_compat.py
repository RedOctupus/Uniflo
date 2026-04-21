from fastapi.testclient import TestClient

from modules.orchestration.api.api import app


def _create_run(client: TestClient):
    response = client.post(
        "/api/runs",
        json={
            "task": "Create frontend-compatible backend shapes",
            "session_id": "session_frontend_compat",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert response.status_code == 200
    return response.json()


def test_chat_run_and_plan_control_shapes_for_future_frontend():
    client = TestClient(app)
    created = _create_run(client)
    run = created["run"]
    plan = created["plan"]

    for field in (
        "run_id",
        "session_id",
        "state",
        "stage",
        "created_at",
        "updated_at",
        "artifact_refs",
        "relation_refs",
    ):
        assert field in run

    for field in (
        "plan_id",
        "run_id",
        "version",
        "status",
        "summary",
        "steps",
        "risks",
        "confirmation_required",
    ):
        assert field in plan

    action = client.post(
        f"/api/runs/{run['run_id']}/plan/actions",
        json={
            "plan_id": plan["plan_id"],
            "version": plan["version"],
            "action": "approve",
        },
    )
    assert action.status_code == 200
    action_data = action.json()
    assert {"ok", "run", "plan", "event"} <= set(action_data)
    assert {"event_id", "event_type", "seq", "visibility"} <= set(
        action_data["event"]
    )


def test_timeline_and_audit_shapes_for_future_frontend():
    client = TestClient(app)
    created = _create_run(client)
    run_id = created["run"]["run_id"]

    events = client.get(f"/api/runs/{run_id}/events")
    assert events.status_code == 200
    event_items = events.json()["events"]
    assert event_items
    for field in (
        "event_id",
        "event_type",
        "stage",
        "state",
        "seq",
        "timestamp",
        "visibility",
        "payload",
    ):
        assert field in event_items[0]

    audit = client.get(f"/api/runs/{run_id}/audit")
    assert audit.status_code == 200
    audit_data = audit.json()
    assert isinstance(audit_data["checkpoints"], list)
    assert isinstance(audit_data["artifact_refs"], list)
    assert isinstance(audit_data["relation_refs"], list)


def test_edit_action_shape_is_explicitly_deferred_for_frontend():
    client = TestClient(app)
    created = _create_run(client)
    run_id = created["run"]["run_id"]
    plan = created["plan"]

    response = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={
            "plan_id": plan["plan_id"],
            "version": plan["version"],
            "action": "edit",
            "reason": "UI edit is not implemented",
        },
    )

    assert response.status_code == 501
    assert "deferred" in response.json()["detail"]
