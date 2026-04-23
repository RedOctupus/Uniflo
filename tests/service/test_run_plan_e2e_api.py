from fastapi.testclient import TestClient
import json

from modules.orchestration.api.api import app
from modules.business_logic.services.planner_llm import PlannerLLMClient, PlannerLLMError
from shared.schemas.run import PlannerFallbackReason


def test_create_approve_status_plan_events_audit_api_flow(monkeypatch):
    client = TestClient(app)

    def fake_generate_plan_text(self, planner_input):
        return json.dumps(
            {
                "summary": "API e2e Shanghai family trip plan",
                "steps": [
                    {
                        "title": "Confirm family pacing and museum priorities",
                        "depends_on": [],
                    },
                    {
                        "title": "Draft day-by-day museum and food route",
                        "depends_on": ["1"],
                    },
                ],
                "risks": ["Museum reservations may be required."],
            }
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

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
    assert plan["planner_mode"] == "llm"
    assert plan["planner_fallback_reason"] is None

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
    assert status.json()["run"]["state"] == "completed"
    assert status.json()["run"]["stage"] == "complete"

    latest_plan = client.get(f"/api/runs/{run_id}/plan")
    assert latest_plan.status_code == 200
    assert latest_plan.json()["plan"]["status"] == "approved"
    assert latest_plan.json()["plan"]["plan_id"] == plan["plan_id"]
    assert latest_plan.json()["plan"]["planner_mode"] == "llm"

    events = client.get(f"/api/runs/{run_id}/events")
    assert events.status_code == 200
    event_data = events.json()["events"]
    assert "plan.approved" in [event["event_type"] for event in event_data]
    assert "run.completed" in [event["event_type"] for event in event_data]
    seqs = [event["seq"] for event in event_data]
    assert seqs == sorted(seqs)
    created_event = next(
        event for event in event_data if event["event_type"] == "plan.created"
    )
    assert created_event["payload"]["planner_mode"] == "llm"
    assert created_event["payload"]["planner_fallback_reason"] is None

    audit = client.get(f"/api/runs/{run_id}/audit")
    assert audit.status_code == 200
    audit_data = audit.json()
    assert audit_data["run_id"] == run_id
    assert isinstance(audit_data["checkpoints"], list)
    assert isinstance(audit_data["artifact_refs"], list)
    assert isinstance(audit_data["relation_refs"], list)


def test_create_replan_status_plan_events_api_flow_with_fallback(monkeypatch):
    client = TestClient(app)

    call_count = {"value": 0}

    def fake_generate_plan_text(self, planner_input):
        call_count["value"] += 1
        if call_count["value"] == 1:
            return json.dumps(
                {
                    "summary": "Initial API e2e model-backed plan",
                    "steps": [{"title": "Build initial travel draft", "depends_on": []}],
                    "risks": [],
                }
            )
        raise PlannerLLMError(
            PlannerFallbackReason.timeout,
            "provider timeout with sk-test-secret-token-1234567890 /Users/fanyuhang/private",
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    created = client.post(
        "/api/runs",
        json={
            "task": "Replan the backend query loop safely",
            "session_id": "session_e2e_replan",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    created_data = created.json()
    run_id = created_data["run"]["run_id"]
    original_plan = created_data["plan"]
    assert original_plan["planner_mode"] == "llm"

    replanned = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={
            "plan_id": original_plan["plan_id"],
            "version": original_plan["version"],
            "action": "replan",
            "reason": "Tighten the plan around API-safe checkpoints.",
        },
    )
    assert replanned.status_code == 200
    replanned_data = replanned.json()
    assert replanned_data["plan"]["version"] == original_plan["version"] + 1
    assert replanned_data["plan"]["planner_mode"] == "rule_fallback"
    assert replanned_data["plan"]["planner_fallback_reason"] == "timeout"
    assert replanned_data["plan"]["supersedes_plan_id"] == original_plan["plan_id"]

    status = client.get(f"/api/runs/{run_id}")
    assert status.status_code == 200
    assert status.json()["run"]["state"] == "awaiting_confirmation"
    assert status.json()["run"]["stage"] == "confirm"

    latest_plan = client.get(f"/api/runs/{run_id}/plan")
    assert latest_plan.status_code == 200
    latest_plan_data = latest_plan.json()["plan"]
    assert latest_plan_data["plan_id"] == replanned_data["plan"]["plan_id"]
    assert latest_plan_data["planner_mode"] == "rule_fallback"
    assert latest_plan_data["planner_fallback_reason"] == "timeout"

    events = client.get(f"/api/runs/{run_id}/events")
    assert events.status_code == 200
    event_data = events.json()["events"]
    replanned_event = next(
        event for event in event_data if event["event_type"] == "plan.replanned"
    )
    assert replanned_event["payload"]["planner_mode"] == "rule_fallback"
    assert replanned_event["payload"]["planner_fallback_reason"] == "timeout"
    assert "sk-test-secret-token" not in json.dumps(event_data, ensure_ascii=False)
    assert "/Users/fanyuhang" not in json.dumps(event_data, ensure_ascii=False)
