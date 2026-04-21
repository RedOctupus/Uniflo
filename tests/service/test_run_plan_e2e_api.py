from fastapi.testclient import TestClient

from modules.orchestration.api.api import app


def test_create_approve_status_plan_events_audit_api_flow():
    client = TestClient(app)

    created = client.post(
        "/api/runs",
        json={
            "task": "Run the US3 backend query loop",
            "session_id": "session_e2e",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    created_data = created.json()
    run_id = created_data["run"]["run_id"]
    plan = created_data["plan"]

    approved = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={
            "plan_id": plan["plan_id"],
            "version": plan["version"],
            "action": "approve",
        },
    )
    assert approved.status_code == 200

    status = client.get(f"/api/runs/{run_id}")
    assert status.status_code == 200
    assert status.json()["run"]["state"] == "running"
    assert status.json()["run"]["stage"] == "execute"

    latest_plan = client.get(f"/api/runs/{run_id}/plan")
    assert latest_plan.status_code == 200
    assert latest_plan.json()["plan"]["status"] == "approved"
    assert latest_plan.json()["plan"]["plan_id"] == plan["plan_id"]

    events = client.get(f"/api/runs/{run_id}/events")
    assert events.status_code == 200
    event_data = events.json()["events"]
    assert "plan.approved" in [event["event_type"] for event in event_data]
    seqs = [event["seq"] for event in event_data]
    assert seqs == sorted(seqs)

    audit = client.get(f"/api/runs/{run_id}/audit")
    assert audit.status_code == 200
    audit_data = audit.json()
    assert audit_data["run_id"] == run_id
    assert isinstance(audit_data["checkpoints"], list)
    assert isinstance(audit_data["artifact_refs"], list)
    assert isinstance(audit_data["relation_refs"], list)
