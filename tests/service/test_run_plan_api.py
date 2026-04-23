import json

from fastapi.testclient import TestClient

from modules.business_logic.models import ExecutionResult
from modules.business_logic.models.skill_route import SkillSelectionOutcome
from modules.business_logic.services.approved_plan_executor import ApprovedPlanExecutor
from modules.orchestration.api.api import app
from modules.orchestration.api import api as api_module
from modules.business_logic.services import run_skill_selector as run_skill_selector_module
from modules.orchestration.run.execution_bridge import ApprovedPlanExecutionBridge
from modules.business_logic.services.planner_llm import PlannerLLMClient, PlannerLLMError
from modules.data_ingest.core.models import Category, DataResult, Platform
from shared.schemas.run import PlannerFallbackReason, SkillSelectionFailureCategory
from shared.schemas.skill_manifest import SkillManifest, SkillStatus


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


def _set_run_skill(run_id: str, skill_id: str = "skills/default/meituan-travel"):
    run = api_module.run_engine.get_run(run_id)
    assert run is not None
    run.second_level_skill_id = skill_id
    api_module.run_engine.store.update_run(run)


def _clear_run_skill(run_id: str):
    run = api_module.run_engine.get_run(run_id)
    assert run is not None
    run.second_level_skill_id = None
    run.shared_context.used_skills = []
    api_module.run_engine.store.update_run(run)


def _manifest(
    *,
    skill_id: str,
    platform: str,
    category: str,
    status: SkillStatus = SkillStatus.ACTIVE,
    description: str = "",
) -> SkillManifest:
    return SkillManifest(
        skill_id=skill_id,
        name=skill_id.split("/")[-1],
        platform=platform,
        category=category,
        created_at="2026-04-22T00:00:00Z",
        updated_at="2026-04-22T00:00:00Z",
        status=status,
        workflow_compatible=True,
        description=description,
        source_ref=skill_id,
        installed_by="test",
    )


def _data_result(query: str) -> DataResult:
    return DataResult(
        batch_id="batch_api",
        query=query,
        platform=Platform.MEITUAN,
        category=Category.HOTEL,
        fetched_at="2026-04-22T00:00:00Z",
        ttl_seconds=1800,
        is_cached=False,
        total=0,
        records=[],
        errors=[],
    )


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


def test_create_run_api_exposes_selector_success_without_envelope_change(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr(
        run_skill_selector_module,
        "list_skill_manifests",
        lambda **filters: [
            _manifest(
                skill_id="skills/default/meituan-travel",
                platform="meituan",
                category="food",
                description="Local travel and leisure skill.",
            )
        ],
    )

    response = client.post(
        "/api/runs",
        json={
            "task": "上海按摩推荐",
            "session_id": "session_api_selector_success",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"ok", "run", "plan"}
    assert data["run"]["state"] == "awaiting_confirmation"
    assert data["run"]["stage"] == "confirm"
    assert any(
        relation["relation_type"] == "uses_skill"
        for relation in data["run"]["relation_refs"]
    )

    events = client.get(f"/api/runs/{data['run']['run_id']}/events")
    event_types = [event["event_type"] for event in events.json()["events"]]
    assert "skill.selection_succeeded" in event_types
    assert "run.skill_bound" in event_types


def test_create_run_api_exposes_selector_failure_without_transport_failure(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr(
        run_skill_selector_module.RunSkillSelectorService,
        "select_for_run",
        classmethod(
            lambda cls, **kwargs: SkillSelectionOutcome(
                selected=False,
                failure_category=SkillSelectionFailureCategory.no_skill_match,
                reason_summary="No local skill matched this request safely.",
                candidate_summaries=[],
            )
        ),
    )

    response = client.post(
        "/api/runs",
        json={
            "task": "整理本周内部会议纪要",
            "session_id": "session_api_selector_failure",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"ok", "run", "plan"}
    assert data["ok"] is True
    assert data["run"]["state"] == "awaiting_confirmation"
    assert data["run"]["stage"] == "confirm"

    events = client.get(f"/api/runs/{data['run']['run_id']}/events")
    failed = [
        event
        for event in events.json()["events"]
        if event["event_type"] == "skill.selection_failed"
    ][0]
    assert failed["payload"]["failure_category"] == "no_skill_match"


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


def test_create_run_with_plan_api_accepts_risk_objects_without_fallback(monkeypatch):
    client = TestClient(app)

    def fake_generate_plan_text(self, planner_input):
        return json.dumps(
            {
                "summary": "Task-specific date-night dining plan",
                "steps": [
                    {
                        "title": "Clarify dining intent",
                        "description": "Pin down the city area and date-night style.",
                        "depends_on": [],
                    },
                    {
                        "title": "Collect meituan restaurant deals",
                        "description": "Gather recent dinner group-buy options.",
                        "depends_on": ["1"],
                    },
                ],
                "risks": [
                    {
                        "risk": "套餐库存变化较快",
                        "mitigation": "下单前再次核对",
                    }
                ],
            }
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    response = client.post(
        "/api/runs",
        json={
            "task": "帮我查上海适合约会的餐厅团购",
            "session_id": "session_api_risk_object",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["ok"] is True
    assert data["plan"]["planner_mode"] == "llm"
    assert data["plan"]["planner_fallback_reason"] is None
    assert data["plan"]["risks"] == ["套餐库存变化较快"]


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


def test_plan_action_api_approve_success_keeps_response_envelope(monkeypatch):
    client = TestClient(app)
    created = _create_run(client, "Approve this plan through the API")
    run_id = created["run"]["run_id"]
    plan = created["plan"]
    _set_run_skill(run_id)

    async def fake_execute(**kwargs):
        return (
            ExecutionResult(
                success=True,
                summary="Executed approved skill candidate successfully.",
                payload={"skill_id": "skills/default/meituan-travel"},
            ),
            _data_result(kwargs["request"]),
        )

    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=fake_execute)
        ),
    )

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
    assert set(data) == {"ok", "run", "plan", "event"}
    assert data["ok"] is True
    assert data["run"]["state"] == "completed"
    assert data["run"]["stage"] == "complete"
    assert data["plan"]["status"] == "approved"
    assert data["event"]["event_id"].startswith("evt_")
    assert data["event"]["event_type"] == "plan.approved"
    assert data["event"]["seq"] > 0
    assert data["event"]["visibility"] == "audit"

    status = client.get(f"/api/runs/{run_id}")
    assert status.status_code == 200
    assert status.json()["run"]["state"] == "completed"

    events = client.get(f"/api/runs/{run_id}/events")
    assert events.status_code == 200
    event_types = [event["event_type"] for event in events.json()["events"]]
    assert "execution.started" in event_types
    assert "execution.step_completed" in event_types
    assert "run.completed" in event_types


def test_plan_action_api_approve_bridge_unavailable_is_additive_failure(monkeypatch):
    client = TestClient(app)
    created = _create_run(client, "Approve this plan through the API without bridge")
    run_id = created["run"]["run_id"]
    plan = created["plan"]

    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(),
    )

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
    assert set(data) == {"ok", "run", "plan", "event"}
    assert data["ok"] is True
    assert data["plan"]["status"] == "approved"
    assert data["run"]["state"] == "failed"
    assert data["run"]["stage"] == "complete"
    assert data["event"]["event_type"] == "plan.approved"

    events = client.get(f"/api/runs/{run_id}/events")
    assert events.status_code == 200
    failed = [event for event in events.json()["events"] if event["event_type"] == "run.failed"][0]
    assert failed["payload"]["failure_category"] == "bridge_unavailable"

    audit = client.get(f"/api/runs/{run_id}/audit")
    checkpoints = audit.json()["checkpoints"]
    assert checkpoints[0]["checkpoint_kind"] == "failure_boundary"
    assert checkpoints[1]["checkpoint_kind"] == "approval_boundary"
    assert checkpoints[1]["recovery_eligible"] is True


def test_plan_action_api_approve_unsupported_plan_is_additive_failure(monkeypatch):
    client = TestClient(app)
    created = _create_run(client, "Approve unsupported API plan")
    run_id = created["run"]["run_id"]
    plan = created["plan"]
    _clear_run_skill(run_id)

    async def should_not_run(**kwargs):
        raise AssertionError("unsupported plan must not reach execution")

    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=should_not_run)
        ),
    )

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
    assert set(data) == {"ok", "run", "plan", "event"}
    assert data["run"]["state"] == "failed"
    assert data["run"]["stage"] == "complete"
    assert data["event"]["event_type"] == "plan.approved"

    events = client.get(f"/api/runs/{run_id}/events")
    assert events.status_code == 200
    failed = [event for event in events.json()["events"] if event["event_type"] == "run.failed"][0]
    assert failed["payload"]["failure_category"] == "unsupported_plan"


def test_plan_action_api_approve_runtime_failure_is_additive_failure(monkeypatch):
    client = TestClient(app)
    created = _create_run(client, "Approve API plan with runtime failure")
    run_id = created["run"]["run_id"]
    plan = created["plan"]
    _set_run_skill(run_id)

    async def fake_runtime_failure(**kwargs):
        return (
            ExecutionResult(
                success=False,
                error_code="SKILL_EXECUTION_FAILED",
                summary="runtime failed with /Users/private/sk-secret-token",
                payload={"secret": "hidden"},
            ),
            None,
        )

    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=fake_runtime_failure)
        ),
    )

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
    assert set(data) == {"ok", "run", "plan", "event"}
    assert data["run"]["state"] == "failed"
    assert data["run"]["stage"] == "complete"
    assert data["event"]["event_type"] == "plan.approved"

    status = client.get(f"/api/runs/{run_id}")
    assert status.status_code == 200
    assert status.json()["run"]["state"] == "failed"

    events = client.get(f"/api/runs/{run_id}/events")
    assert events.status_code == 200
    event_types = [event["event_type"] for event in events.json()["events"]]
    assert "execution.started" in event_types
    assert "execution.step_failed" in event_types
    failed = [event for event in events.json()["events"] if event["event_type"] == "run.failed"][0]
    assert failed["payload"]["failure_category"] == "runtime_failure"


def test_checkpoint_recover_api_reenters_same_execution_bridge(monkeypatch):
    client = TestClient(app)
    created = _create_run(client, "Recover this plan through the API")
    run_id = created["run"]["run_id"]
    plan = created["plan"]
    _set_run_skill(run_id)

    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(),
    )

    approve = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={
            "plan_id": plan["plan_id"],
            "version": plan["version"],
            "action": "approve",
        },
    )
    assert approve.status_code == 200

    audit = client.get(f"/api/runs/{run_id}/audit").json()
    checkpoint_id = next(
        item["checkpoint_id"]
        for item in audit["checkpoints"]
        if item["checkpoint_kind"] == "approval_boundary" and item["recovery_eligible"] is True
    )

    async def fake_execute(**kwargs):
        return (
            ExecutionResult(
                success=True,
                summary="Executed approved skill candidate successfully.",
                payload={"skill_id": "skills/default/meituan-travel"},
            ),
            _data_result(kwargs["request"]),
        )

    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=fake_execute)
        ),
    )

    recovered = client.post(
        f"/api/runs/{run_id}/checkpoints/{checkpoint_id}/recover",
        json={"requested_by": "default_user"},
    )

    assert recovered.status_code == 200
    data = recovered.json()
    assert set(data) == {"ok", "run", "plan", "event"}
    assert data["run"]["state"] == "completed"
    assert data["run"]["stage"] == "complete"
    assert data["event"]["event_type"] == "checkpoint.recovered"


def test_checkpoint_recover_api_rejects_ineligible_checkpoint(monkeypatch):
    client = TestClient(app)
    created = _create_run(client, "Reject checkpoint recovery through the API")
    run_id = created["run"]["run_id"]
    plan = created["plan"]
    _set_run_skill(run_id)

    async def fake_runtime_failure(**kwargs):
        return (
            ExecutionResult(
                success=False,
                error_code="SKILL_EXECUTION_FAILED",
                summary="runtime failed safely",
                payload={},
            ),
            None,
        )

    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=fake_runtime_failure)
        ),
    )

    approve = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={
            "plan_id": plan["plan_id"],
            "version": plan["version"],
            "action": "approve",
        },
    )
    assert approve.status_code == 200

    audit = client.get(f"/api/runs/{run_id}/audit").json()
    failure_checkpoint_id = next(
        item["checkpoint_id"]
        for item in audit["checkpoints"]
        if item["checkpoint_kind"] == "failure_boundary"
    )

    recovered = client.post(
        f"/api/runs/{run_id}/checkpoints/{failure_checkpoint_id}/recover",
        json={"requested_by": "default_user"},
    )

    assert recovered.status_code == 409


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
    assert set(data) == {"ok", "run", "plan", "event"}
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
    assert set(data) == {"ok", "run", "plan", "event"}
    assert data["run"]["state"] == "awaiting_confirmation"
    assert data["run"]["stage"] == "confirm"
    assert data["plan"]["plan_id"] != plan["plan_id"]
    assert data["plan"]["version"] == plan["version"] + 1
    assert data["plan"]["status"] == "awaiting_confirmation"
    assert data["plan"]["supersedes_plan_id"] == plan["plan_id"]
    assert data["plan"]["planner_mode"] == "llm"
    assert data["event"]["event_type"] == "plan.replanned"


def test_plan_action_api_replan_keeps_envelope_and_surfaces_selector_failure(monkeypatch):
    client = TestClient(app)
    created = _create_run(client, "Replan this task through the API")
    run_id = created["run"]["run_id"]
    plan = created["plan"]

    monkeypatch.setattr(
        run_skill_selector_module.RunSkillSelectorService,
        "select_for_run",
        classmethod(
            lambda cls, **kwargs: SkillSelectionOutcome(
                selected=False,
                failure_category=SkillSelectionFailureCategory.ambiguous_skill_match,
                reason_summary="Two local skills matched with similar confidence.",
                candidate_summaries=[],
            )
        ),
    )

    response = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={
            "plan_id": plan["plan_id"],
            "version": plan["version"],
            "action": "replan",
            "reason": "Tighten selector behavior",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert set(data) == {"ok", "run", "plan", "event"}
    assert data["run"]["state"] == "awaiting_confirmation"
    assert data["run"]["stage"] == "confirm"
    assert data["event"]["event_type"] == "plan.replanned"

    events = client.get(f"/api/runs/{run_id}/events")
    failed = [
        event
        for event in events.json()["events"]
        if event["event_type"] == "skill.selection_failed"
    ][-1]
    assert failed["payload"]["failure_category"] == "ambiguous_skill_match"


def test_plan_action_api_approve_reuses_auto_bound_skill_without_manual_mutation(
    monkeypatch,
):
    client = TestClient(app)
    monkeypatch.setattr(
        run_skill_selector_module,
        "list_skill_manifests",
        lambda **filters: [
            _manifest(
                skill_id="skills/default/meituan-travel",
                platform="meituan",
                category="food",
                description="Local travel and leisure skill.",
            )
        ],
    )
    created = _create_run(client, "上海按摩推荐")
    run_id = created["run"]["run_id"]
    plan = created["plan"]

    async def fake_execute(**kwargs):
        return (
            ExecutionResult(
                success=True,
                summary="Executed approved skill candidate successfully.",
                payload={"skill_id": "skills/default/meituan-travel"},
            ),
            _data_result(kwargs["request"]),
        )

    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=fake_execute)
        ),
    )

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
    assert set(data) == {"ok", "run", "plan", "event"}
    assert data["run"]["state"] == "completed"
    assert data["event"]["event_type"] == "plan.approved"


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
