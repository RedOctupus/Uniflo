from fastapi.testclient import TestClient

from modules.business_logic.models import ExecutionResult
from modules.business_logic.models.skill_route import SkillSelectionOutcome
from modules.business_logic.services.approved_plan_executor import ApprovedPlanExecutor
from modules.business_logic.services import run_skill_selector as run_skill_selector_module
from modules.data_ingest.core.models import Category, DataResult, Platform
from modules.orchestration.api import api as api_module
from modules.orchestration.api.api import app
from modules.orchestration.run.execution_bridge import ApprovedPlanExecutionBridge
from shared.schemas.run import SkillSelectionFailureCategory
from shared.schemas.skill_manifest import SkillManifest, SkillStatus


def _data_result(query: str) -> DataResult:
    return DataResult(
        batch_id="batch_timeline",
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


def _set_run_skill(run_id: str, skill_id: str = "skills/default/meituan-travel"):
    run = api_module.run_engine.get_run(run_id)
    assert run is not None
    run.second_level_skill_id = skill_id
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


def test_timeline_and_audit_expose_execution_events_and_refs_on_success(monkeypatch):
    client = TestClient(app)
    created = _create_run(client, "Query execution success timeline")
    run_id = created["run"]["run_id"]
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

    _apply_action(client, run_id, created["plan"], "approve")

    events = client.get(f"/api/runs/{run_id}/events")
    assert events.status_code == 200
    event_types = [event["event_type"] for event in events.json()["events"]]
    assert "execution.started" in event_types
    assert "execution.step_started" in event_types
    assert "execution.step_completed" in event_types
    assert "artifact.created" in event_types
    assert "audit.relation_recorded" in event_types
    assert "run.completed" in event_types

    audit = client.get(f"/api/runs/{run_id}/audit")
    assert audit.status_code == 200
    audit_data = audit.json()
    assert len(audit_data["artifact_refs"]) >= 1
    assert any(
        relation["relation_type"] == "produced_artifact"
        for relation in audit_data["relation_refs"]
    )
    assert any(
        relation["relation_type"] == "uses_skill"
        for relation in audit_data["relation_refs"]
    )


def test_timeline_and_audit_expose_selector_success_before_approval(monkeypatch):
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

    events = client.get(f"/api/runs/{run_id}/events")
    event_types = [event["event_type"] for event in events.json()["events"]]
    assert "skill.selection_succeeded" in event_types
    assert "run.skill_bound" in event_types

    audit = client.get(f"/api/runs/{run_id}/audit").json()
    assert any(
        relation["relation_type"] == "uses_skill"
        for relation in audit["relation_refs"]
    )


def test_timeline_exposes_bounded_selector_failure_before_approval(monkeypatch):
    client = TestClient(app)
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
    created = _create_run(client, "Create selector failure timeline")
    run_id = created["run"]["run_id"]

    events = client.get(f"/api/runs/{run_id}/events").json()["events"]
    selector_failed = [
        event for event in events if event["event_type"] == "skill.selection_failed"
    ][0]
    assert selector_failed["payload"]["failure_category"] == "ambiguous_skill_match"


def test_timeline_and_audit_distinguish_prestart_and_runtime_failures(monkeypatch):
    client = TestClient(app)

    created_prestart = _create_run(client, "Query bridge unavailable timeline")
    run_id_prestart = created_prestart["run"]["run_id"]
    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(),
    )
    _apply_action(client, run_id_prestart, created_prestart["plan"], "approve")

    prestart_events = client.get(f"/api/runs/{run_id_prestart}/events").json()["events"]
    prestart_types = [event["event_type"] for event in prestart_events]
    assert "execution.started" not in prestart_types
    failed_event = [event for event in prestart_events if event["event_type"] == "run.failed"][0]
    assert failed_event["payload"]["failure_category"] == "bridge_unavailable"

    created_runtime = _create_run(client, "Query runtime failure timeline")
    run_id_runtime = created_runtime["run"]["run_id"]
    _set_run_skill(run_id_runtime)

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
    _apply_action(client, run_id_runtime, created_runtime["plan"], "approve")

    runtime_events = client.get(f"/api/runs/{run_id_runtime}/events").json()["events"]
    runtime_types = [event["event_type"] for event in runtime_events]
    assert "execution.started" in runtime_types
    assert "execution.step_failed" in runtime_types
    runtime_failed = [event for event in runtime_events if event["event_type"] == "run.failed"][0]
    assert runtime_failed["payload"]["failure_category"] == "runtime_failure"

    runtime_audit = client.get(f"/api/runs/{run_id_runtime}/audit").json()
    assert runtime_audit["artifact_refs"] == []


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


def test_audit_summary_exposes_additive_checkpoint_metadata_on_failure(monkeypatch):
    client = TestClient(app)
    created = _create_run(client, "Query checkpoint audit metadata")
    run_id = created["run"]["run_id"]

    monkeypatch.setattr(
        type(api_module.run_engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(),
    )
    _apply_action(client, run_id, created["plan"], "approve")

    response = client.get(f"/api/runs/{run_id}/audit")
    assert response.status_code == 200
    checkpoints = response.json()["checkpoints"]
    assert checkpoints[0]["checkpoint_kind"] == "failure_boundary"
    assert checkpoints[1]["checkpoint_kind"] == "approval_boundary"
    assert checkpoints[1]["recovery_action"] == "re_enter_execution_bridge"
    assert checkpoints[1]["recovery_eligible"] is True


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
