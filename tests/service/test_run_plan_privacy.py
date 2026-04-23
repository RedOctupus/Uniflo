import sqlite3

from fastapi.testclient import TestClient

from modules.audit_trace.store.run_store import RunStore
from modules.business_logic.models import ExecutionResult
from modules.business_logic.models.skill_route import SkillSelectionCandidateSummary, SkillSelectionOutcome
from modules.business_logic.services.approved_plan_executor import ApprovedPlanExecutor
from modules.business_logic.services.planner_llm import PlannerLLMClient, PlannerLLMError
from modules.business_logic.services import run_skill_selector as run_skill_selector_module
from modules.data_ingest.core.models import Category, DataResult, Platform
from modules.orchestration.api import api as api_module
from modules.orchestration.api.api import app
from modules.orchestration.run.execution_bridge import ApprovedPlanExecutionBridge
from modules.orchestration.run.engine import RunEngine
from shared.schemas.run import PlannerFallbackReason, SkillSelectionFailureCategory


def _walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _walk_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_strings(item)


def _data_result(query: str) -> DataResult:
    return DataResult(
        batch_id="batch_privacy",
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


def _set_run_skill(run_id: str, skill_id: str = "skills/default/meituan-travel"):
    run = api_module.run_engine.get_run(run_id)
    assert run is not None
    run.second_level_skill_id = skill_id
    api_module.run_engine.store.update_run(run)


def test_event_timeline_query_redacts_paths_tokens_and_bounds_payload_strings():
    client = TestClient(app)
    sensitive_task = (
        "Investigate /Users/fanyuhang/Documents/OpenUniflo/Uniflo/.env "
        "using token sk-test-secret-token-1234567890 and summarize. "
        + "extra detail " * 80
    )
    created = client.post(
        "/api/runs",
        json={
            "task": sensitive_task,
            "session_id": "session_privacy",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    run_id = created.json()["run"]["run_id"]

    response = client.get(f"/api/runs/{run_id}/events")

    assert response.status_code == 200
    serialized = response.text
    assert "/Users/" not in serialized
    assert ".env" not in serialized
    assert "sk-test-secret-token" not in serialized

    for event in response.json()["events"]:
        for text in _walk_strings(event["payload"]):
            assert len(text) <= 260


def test_selector_failure_events_redact_paths_tokens_and_internal_context(monkeypatch):
    client = TestClient(app)
    monkeypatch.setattr(
        run_skill_selector_module.RunSkillSelectorService,
        "select_for_run",
        classmethod(
            lambda cls, **kwargs: SkillSelectionOutcome(
                selected=False,
                failure_category=SkillSelectionFailureCategory.no_skill_match,
                reason_summary=(
                    'Selector saw /Users/fanyuhang/Documents/OpenUniflo/.env '
                    'token=sk-test-secret-token-1234567890 raw internal context'
                ),
                candidate_summaries=[
                    SkillSelectionCandidateSummary(
                        skill_id="skills/default/meituan-travel",
                        score=0.9,
                        executable=False,
                        reason_summary=(
                            "raw context from /Users/private/path with "
                            "sk-test-secret-token-1234567890"
                        ),
                    )
                ],
            )
        ),
    )

    created = client.post(
        "/api/runs",
        json={
            "task": "Selector privacy boundaries",
            "session_id": "session_selector_privacy",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    run_id = created.json()["run"]["run_id"]

    events = client.get(f"/api/runs/{run_id}/events")
    assert events.status_code == 200
    serialized = events.text
    assert "/Users/" not in serialized
    assert "sk-test-secret-token" not in serialized
    assert ".env" not in serialized
    assert "raw internal context" in serialized


def test_audit_query_returns_references_without_private_runtime_snapshots():
    client = TestClient(app)
    created = client.post(
        "/api/runs",
        json={
            "task": "Audit summary should expose references only",
            "session_id": "session_privacy_audit",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    run_id = created.json()["run"]["run_id"]

    response = client.get(f"/api/runs/{run_id}/audit")

    assert response.status_code == 200
    data = response.json()
    assert "shared_context_snapshot" not in response.text
    assert isinstance(data["checkpoints"], list)
    assert isinstance(data["artifact_refs"], list)
    assert isinstance(data["relation_refs"], list)


def test_fallback_api_surfaces_only_safe_planner_markers(monkeypatch):
    client = TestClient(app)

    def fake_generate_plan_text(self, planner_input):
        raise PlannerLLMError(
            PlannerFallbackReason.model_error,
            "Traceback: /Users/fanyuhang/.env token=sk-test-secret-token-1234567890",
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    created = client.post(
        "/api/runs",
        json={
            "task": "Audit fallback privacy boundaries",
            "session_id": "session_privacy_fallback",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    body = created.text
    assert "Traceback" not in body
    assert "sk-test-secret-token" not in body
    assert "/Users/" not in body

    data = created.json()
    assert data["plan"]["planner_mode"] == "rule_fallback"
    assert data["plan"]["planner_fallback_reason"] == "model_error"

    events = client.get(f"/api/runs/{data['run']['run_id']}/events")
    assert events.status_code == 200
    serialized_events = events.text
    assert "Traceback" not in serialized_events
    assert "sk-test-secret-token" not in serialized_events
    assert "/Users/" not in serialized_events


def test_fallback_does_not_persist_raw_model_output_or_exception_details(tmp_path, monkeypatch):
    engine = RunEngine(RunStore(db_path=tmp_path / "run_plan_privacy.db"))

    def fake_generate_plan_text(self, planner_input):
        raise PlannerLLMError(
            PlannerFallbackReason.model_error,
            'Traceback: File "/Users/fanyuhang/Documents/OpenUniflo/Uniflo/.env" token=sk-test-secret-token-1234567890',
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    result = engine.create_run_for_task(
        "Create a backend-first fallback plan",
        session_id="session_store_privacy",
        owner_id="default_user",
        source="chat",
        target_type="prompt",
    )

    plan = result["plan"]
    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.model_error

    with sqlite3.connect(tmp_path / "run_plan_privacy.db") as conn:
        rows = conn.execute("select summary, steps_json, risks_json from plans").fetchall()
        payload_rows = conn.execute("select payload_json from run_events").fetchall()

    serialized = " ".join(
        [item for row in rows for item in row if item]
        + [row[0] for row in payload_rows if row[0]]
    )
    assert "Traceback" not in serialized
    assert "sk-test-secret-token" not in serialized
    assert "/Users/" not in serialized


def test_execution_bridge_runtime_failure_surfaces_only_safe_payloads(monkeypatch):
    client = TestClient(app)
    created = client.post(
        "/api/runs",
        json={
            "task": "Execution bridge runtime privacy",
            "session_id": "session_runtime_privacy",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    run_id = created.json()["run"]["run_id"]
    _set_run_skill(run_id)

    async def fake_runtime_failure(**kwargs):
        return (
            ExecutionResult(
                success=False,
                error_code="SKILL_EXECUTION_FAILED",
                summary='Traceback /Users/fanyuhang/.env token=sk-test-secret-token-1234567890 raw stdout/stderr',
                payload={"private": "raw provider response"},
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
            "plan_id": created.json()["plan"]["plan_id"],
            "version": created.json()["plan"]["version"],
            "action": "approve",
        },
    )
    assert response.status_code == 200

    events = client.get(f"/api/runs/{run_id}/events")
    audit = client.get(f"/api/runs/{run_id}/audit")
    serialized = events.text + audit.text + response.text
    assert "Traceback" not in serialized
    assert "sk-test-secret-token" not in serialized
    assert "/Users/" not in serialized
    assert "raw provider response" not in serialized


def test_execution_bridge_success_audit_refs_remain_reference_only(monkeypatch):
    client = TestClient(app)
    created = client.post(
        "/api/runs",
        json={
            "task": "Execution bridge success privacy",
            "session_id": "session_success_privacy",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    run_id = created.json()["run"]["run_id"]
    _set_run_skill(run_id)

    async def fake_execute(**kwargs):
        return (
            ExecutionResult(
                success=True,
                summary="Executed approved skill candidate successfully.",
                payload={
                    "skill_id": "skills/default/meituan-travel",
                    "result_path": "/Users/fanyuhang/private/result.json",
                },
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
            "plan_id": created.json()["plan"]["plan_id"],
            "version": created.json()["plan"]["version"],
            "action": "approve",
        },
    )
    assert response.status_code == 200

    audit = client.get(f"/api/runs/{run_id}/audit")
    assert audit.status_code == 200
    serialized = audit.text
    assert "/Users/" not in serialized
    assert "result.json" not in serialized
    assert "artifact://" in serialized


def test_checkpoint_recovery_payloads_remain_bounded(monkeypatch):
    client = TestClient(app)
    created = client.post(
        "/api/runs",
        json={
            "task": "Recovery privacy boundary",
            "session_id": "session_recovery_privacy",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    run_id = created.json()["run"]["run_id"]
    plan_id = created.json()["plan"]["plan_id"]
    version = created.json()["plan"]["version"]
    _set_run_skill(run_id)

    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(),
    )

    approve = client.post(
        f"/api/runs/{run_id}/plan/actions",
        json={"plan_id": plan_id, "version": version, "action": "approve"},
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
                payload={"path": "/Users/private/result.json"},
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
        json={"requested_by": "token=sk-test-secret-token-1234567890 /Users/private"},
    )
    assert recovered.status_code == 200

    events = client.get(f"/api/runs/{run_id}/events")
    serialized = events.text + recovered.text
    assert "sk-test-secret-token" not in serialized
    assert "/Users/" not in serialized
