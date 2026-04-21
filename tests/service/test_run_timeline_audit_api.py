from fastapi.testclient import TestClient

from modules.orchestration.api.api import app


def _create_run(client: TestClient, task: str = "Create a queryable run"):
    response = client.post(
        "/api/runs",
        json={
            "task": task,
            "session_id": "session_timeline",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert response.status_code == 200
    return response.json()


def _apply_action(client: TestClient, run_id: str, plan: dict, action: str, reason=None):
    payload = {
        "plan_id": plan["plan_id"],
        "version": plan["version"],
        "action": action,
    }
    if reason is not None:
        payload["reason"] = reason
    response = client.post(f"/api/runs/{run_id}/plan/actions", json=payload)
    assert response.status_code == 200
    return response.json()


def test_get_run_status_returns_contract_fields_and_safe_refs():
    client = TestClient(app)
    created = _create_run(client, "Query run status")
    run_id = created["run"]["run_id"]

    response = client.get(f"/api/runs/{run_id}")

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["run"]["run_id"] == run_id
    assert data["run"]["session_id"] == "session_timeline"
    assert data["run"]["owner_id"] == "default_user"
    assert data["run"]["source"] == "chat"
    assert data["run"]["target_type"] == "prompt"
    assert data["run"]["state"] == "awaiting_confirmation"
    assert data["run"]["stage"] == "confirm"
    assert isinstance(data["run"]["artifact_refs"], list)
    assert isinstance(data["run"]["relation_refs"], list)


def test_get_latest_plan_preserves_replan_supersession_metadata():
    client = TestClient(app)
    created = _create_run(client, "Query latest plan after replan")
    run_id = created["run"]["run_id"]
    original_plan = created["plan"]
    _apply_action(
        client,
        run_id,
        original_plan,
        "replan",
        reason="Add timeline query verification",
    )

    response = client.get(f"/api/runs/{run_id}/plan")

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["plan"]["run_id"] == run_id
    assert data["plan"]["version"] == original_plan["version"] + 1
    assert data["plan"]["status"] == "awaiting_confirmation"
    assert data["plan"]["supersedes_plan_id"] == original_plan["plan_id"]


def test_get_event_timeline_returns_strictly_ordered_safe_events():
    client = TestClient(app)
    created = _create_run(client, "Query ordered event timeline")
    run_id = created["run"]["run_id"]
    _apply_action(client, run_id, created["plan"], "approve")

    response = client.get(f"/api/runs/{run_id}/events")

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    seqs = [event["seq"] for event in data["events"]]
    assert seqs == sorted(seqs)
    assert len(seqs) == len(set(seqs))
    assert "plan.approved" in [event["event_type"] for event in data["events"]]
    assert all(isinstance(event["payload"], dict) for event in data["events"])
    assert all("visibility" in event for event in data["events"])


def test_get_audit_summary_returns_explicit_reference_arrays():
    client = TestClient(app)
    created = _create_run(client, "Query audit summary")
    run_id = created["run"]["run_id"]

    response = client.get(f"/api/runs/{run_id}/audit")

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["run_id"] == run_id
    assert isinstance(data["checkpoints"], list)
    assert isinstance(data["artifact_refs"], list)
    assert isinstance(data["relation_refs"], list)
    assert any(
        relation["relation_type"] == "has_plan"
        for relation in data["relation_refs"]
    )


def test_run_timeline_queries_return_not_found_for_unknown_run():
    client = TestClient(app)

    for path in (
        "/api/runs/run_missing",
        "/api/runs/run_missing/plan",
        "/api/runs/run_missing/events",
        "/api/runs/run_missing/audit",
    ):
        response = client.get(path)
        assert response.status_code == 404
