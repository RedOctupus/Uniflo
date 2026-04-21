from fastapi.testclient import TestClient
import json

from modules.orchestration.api.api import app
from modules.business_logic.services.planner_llm import PlannerLLMClient, PlannerLLMError
from shared.schemas.run import PlannerFallbackReason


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


def test_create_run_with_plan_api_uses_llm_planner_when_available(monkeypatch):
    client = TestClient(app)

    def fake_generate_plan_text(self, planner_input):
        assert planner_input.domain in {"general", "travel", "local_life", "weather", "shopping"}
        return json.dumps(
            {
                "summary": "Task-specific Shanghai family trip plan",
                "steps": [
                    {
                        "title": "Review family travel constraints",
                        "description": "Check destination, duration, and family-friendly pacing.",
                        "depends_on": [],
                        "assigned_role": "planner",
                        "expected_output": "Confirmed travel constraints",
                    },
                    {
                        "title": "Outline itinerary structure",
                        "description": "Break the trip into daily museum and food segments.",
                        "depends_on": ["1"],
                        "assigned_role": "planner",
                        "expected_output": "A draft daily itinerary",
                    },
                ],
                "risks": ["Dates are still implicit."],
            }
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    response = client.post(
        "/api/runs",
        json={
            "task": "帮我规划一个三天上海亲子旅行，包含美食和博物馆",
            "session_id": "session_api_llm",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["run"]["run_id"].startswith("run_")
    assert data["plan"]["planner_mode"] == "llm"
    assert data["plan"]["summary"] == "Task-specific Shanghai family trip plan"
    assert data["plan"]["steps"][1]["depends_on"] == ["step_1"]


def test_create_run_with_plan_api_falls_back_when_model_output_is_invalid(monkeypatch):
    client = TestClient(app)

    def fake_generate_plan_text(self, planner_input):
        return "not-json"

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    response = client.post(
        "/api/runs",
        json={
            "task": "帮我规划一个三天上海亲子旅行，包含美食和博物馆",
            "session_id": "session_api_fallback_invalid_json",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["run"]["run_id"].startswith("run_")
    assert data["plan"]["planner_mode"] == "rule_fallback"
    assert data["plan"]["planner_fallback_reason"] == "invalid_json"
    assert data["plan"]["steps"]


def test_create_run_with_plan_api_falls_back_when_provider_errors(monkeypatch):
    client = TestClient(app)

    def fake_generate_plan_text(self, planner_input):
        raise PlannerLLMError(
            PlannerFallbackReason.model_error,
            "provider failed with sensitive token sk-test-secret-token-1234567890",
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    response = client.post(
        "/api/runs",
        json={
            "task": "帮我规划一个三天上海亲子旅行，包含美食和博物馆",
            "session_id": "session_api_fallback_model_error",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["plan"]["planner_mode"] == "rule_fallback"
    assert data["plan"]["planner_fallback_reason"] == "model_error"
    assert "sk-test-secret-token" not in response.text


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

    def fake_generate_plan_text(self, planner_input):
        assert planner_input.mode == "replan"
        assert planner_input.previous_plan_id is not None
        assert planner_input.previous_plan_version == 1
        assert planner_input.previous_plan_summary is not None
        assert planner_input.replan_reason_summary == "Add explicit API validation before execution."
        return json.dumps(
            {
                "summary": "Replanned API verification plan",
                "steps": [
                    {"title": "Refine API coverage", "depends_on": []},
                    {"title": "Add confirm-stage checks", "depends_on": ["1"]},
                ],
                "risks": [],
            }
        )

    from pytest import MonkeyPatch

    monkeypatch = MonkeyPatch()
    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    created = _create_run(client, "Replan this task through the API")
    run_id = created["run"]["run_id"]
    plan = created["plan"]

    try:
        response = client.post(
            f"/api/runs/{run_id}/plan/actions",
            json={
                "plan_id": plan["plan_id"],
                "version": plan["version"],
                "action": "replan",
                "reason": "Add explicit API validation before execution.",
            },
        )
    finally:
        monkeypatch.undo()

    assert response.status_code == 200
    data = response.json()
    assert data["run"]["state"] == "awaiting_confirmation"
    assert data["run"]["stage"] == "confirm"
    assert data["plan"]["plan_id"] != plan["plan_id"]
    assert data["plan"]["version"] == plan["version"] + 1
    assert data["plan"]["status"] == "awaiting_confirmation"
    assert data["plan"]["supersedes_plan_id"] == plan["plan_id"]
    assert data["plan"]["planner_mode"] == "llm"
    assert data["event"]["event_type"] == "plan.replanned"


def test_plan_action_api_replan_falls_back_with_safe_markers(monkeypatch):
    client = TestClient(app)
    created = _create_run(client, "Replan this task through the API")
    run_id = created["run"]["run_id"]
    plan = created["plan"]

    def fake_generate_plan_text(self, planner_input):
        raise PlannerLLMError(
            PlannerFallbackReason.missing_config,
            "provider config missing /Users/fanyuhang/.env sk-test-secret-token-1234567890",
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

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
    assert data["plan"]["planner_mode"] == "rule_fallback"
    assert data["plan"]["planner_fallback_reason"] == "missing_config"
    assert data["plan"]["supersedes_plan_id"] == plan["plan_id"]
    assert data["event"]["event_type"] == "plan.replanned"
    assert "/Users/" not in response.text
    assert "sk-test-secret-token" not in response.text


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
