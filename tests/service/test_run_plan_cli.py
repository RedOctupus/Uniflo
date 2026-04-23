import json

from modules.business_logic.models import ExecutionResult
from modules.business_logic.models.skill_route import SkillSelectionOutcome
from modules.business_logic.services.approved_plan_executor import ApprovedPlanExecutor
from modules.business_logic.services.planner_llm import PlannerLLMClient
from modules.business_logic.services import run_skill_selector as run_skill_selector_module
from modules.data_ingest.core.models import Category, DataResult, Platform
from modules.orchestration.api.run_service import RunPlanCliService, run_plan_cli
from modules.orchestration.run.execution_bridge import ApprovedPlanExecutionBridge
from shared.schemas.run import SkillSelectionFailureCategory
from shared.schemas.skill_manifest import SkillManifest, SkillStatus

def _json(stdout: str):
    return json.loads(stdout.strip())


def _service(tmp_path) -> RunPlanCliService:
    return RunPlanCliService(db_path=str(tmp_path / "run_plan_cli.db"))


def _set_run_skill(service: RunPlanCliService, run_id: str, skill_id: str = "skills/default/meituan-travel"):
    run = service.engine.get_run(run_id)
    assert run is not None
    run.second_level_skill_id = skill_id
    service.engine.store.update_run(run)


def _clear_run_skill(service: RunPlanCliService, run_id: str):
    run = service.engine.get_run(run_id)
    assert run is not None
    run.second_level_skill_id = None
    run.shared_context.used_skills = []
    service.engine.store.update_run(run)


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
        batch_id="batch_cli",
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


def _use_rule_fallback(monkeypatch):
    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", lambda self, planner_input: "not-json")


def _run_cli(monkeypatch, capsys, tmp_path, *args):
    _use_rule_fallback(monkeypatch)
    code = run_plan_cli(["--db-path", str(tmp_path / "run_plan_cli.db"), *args])
    captured = capsys.readouterr()
    return code, _json(captured.out)


def test_run_plan_cli_create_action_status_plan_events(tmp_path, monkeypatch, capsys):
    create_code, create_data = _run_cli(
        monkeypatch,
        capsys,
        tmp_path,
        "create",
        "--task",
        "Create a CLI-verifiable backend plan",
        "--session-id",
        "session_cli",
    )
    assert create_code == 0
    assert create_data["ok"] is True
    assert create_data["run_id"].startswith("run_")
    assert create_data["plan_id"].startswith("plan_")
    assert create_data["plan_version"] == 1
    assert create_data["run_state"] == "awaiting_confirmation"
    assert create_data["run_stage"] == "confirm"
    service = _service(tmp_path)
    _clear_run_skill(service, create_data["run_id"])

    approve_code, approve_data = _run_cli(
        monkeypatch,
        capsys,
        tmp_path,
        "action",
        "--run-id",
        create_data["run_id"],
        "--plan-id",
        create_data["plan_id"],
        "--version",
        str(create_data["plan_version"]),
        "--action",
        "approve",
    )
    assert approve_code == 0
    assert approve_data["ok"] is True
    assert approve_data["plan_status"] == "approved"
    assert approve_data["run_state"] == "failed"
    assert approve_data["run_stage"] == "complete"
    assert approve_data["event_seq"] > 0

    status_code, status_data = _run_cli(
        monkeypatch, capsys, tmp_path, "status", "--run-id", create_data["run_id"]
    )
    assert status_code == 0
    assert status_data["run"]["state"] == "failed"

    plan_code, plan_payload = _run_cli(
        monkeypatch, capsys, tmp_path, "plan", "--run-id", create_data["run_id"]
    )
    assert plan_code == 0
    plan_data = plan_payload["plan"]
    assert plan_data["status"] == "approved"
    assert plan_data["summary"]
    if "planner_mode" in plan_data:
        assert plan_data["planner_mode"] in {"llm", "rule_fallback", None}
    if "planner_fallback_reason" in plan_data:
        assert plan_data["planner_fallback_reason"] in {
            "missing_config",
            "missing_api_key",
            "model_error",
            "timeout",
            "invalid_json",
            "invalid_plan",
            None,
        }

    events_code, events_payload = _run_cli(
        monkeypatch, capsys, tmp_path, "events", "--run-id", create_data["run_id"]
    )
    assert events_code == 0
    event_data = events_payload["events"]
    seqs = [event["seq"] for event in event_data]
    assert seqs == sorted(seqs)
    assert "plan.approved" in [event["event_type"] for event in event_data]
    failed = [event for event in event_data if event["event_type"] == "run.failed"][0]
    assert failed["payload"]["failure_category"] == "unsupported_plan"


def test_run_plan_cli_create_and_events_expose_selector_success_compatibly(
    tmp_path, monkeypatch, capsys
):
    _use_rule_fallback(monkeypatch)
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
    service = _service(tmp_path)
    created = service.create(
        task="上海按摩推荐",
        session_id="session_cli_selector_success",
        source="chat",
    )

    assert set(created) == {
        "ok",
        "plan_id",
        "plan_version",
        "run_id",
        "run_stage",
        "run_state",
    }
    assert created["run_state"] == "awaiting_confirmation"
    assert created["run_stage"] == "confirm"

    status = service.status(run_id=created["run_id"])
    assert status["run"].state == "awaiting_confirmation"

    events = service.events(run_id=created["run_id"])
    event_types = [event["event_type"] for event in events["events"]]
    assert "skill.selection_succeeded" in event_types
    assert "run.skill_bound" in event_types


def test_run_plan_cli_selector_failures_surface_in_events_not_transport(
    tmp_path, monkeypatch
):
    _use_rule_fallback(monkeypatch)
    service = _service(tmp_path)
    monkeypatch.setattr(
        run_skill_selector_module.RunSkillSelectorService,
        "select_for_run",
        classmethod(
            lambda cls, **kwargs: SkillSelectionOutcome(
                selected=False,
                failure_category=SkillSelectionFailureCategory.unsupported_for_execution,
                reason_summary="Current plan needs more than one skill.",
                candidate_summaries=[],
            )
        ),
    )

    created = service.create(
        task="Create a CLI selector failure case",
        session_id="session_cli_selector_failure",
        source="chat",
    )

    assert created["ok"] is True
    status = service.status(run_id=created["run_id"])
    assert status["run"].state == "awaiting_confirmation"

    events = service.events(run_id=created["run_id"])
    failed = [
        event
        for event in events["events"]
        if event["event_type"] == "skill.selection_failed"
    ][0]
    assert failed["payload"]["failure_category"] == "unsupported_for_execution"


def test_run_plan_cli_service_approve_success_keeps_existing_surface(monkeypatch, tmp_path):
    _use_rule_fallback(monkeypatch)
    service = _service(tmp_path)
    created = service.create(
        task="Create a CLI success bridge case",
        session_id="session_cli_success",
        source="chat",
    )
    _set_run_skill(service, created["run_id"])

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
        type(service.engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=fake_execute)
        ),
    )

    approved = service.action(
        run_id=created["run_id"],
        plan_id=created["plan_id"],
        version=created["plan_version"],
        action="approve",
    )

    assert set(approved) == {
        "ok",
        "run_id",
        "plan_id",
        "plan_version",
        "plan_status",
        "run_state",
        "run_stage",
        "event_seq",
        "event_type",
    }
    assert approved["ok"] is True
    assert approved["plan_status"] == "approved"
    assert approved["run_state"] == "completed"
    assert approved["run_stage"] == "complete"
    assert approved["event_type"] == "plan.approved"

    status = service.status(run_id=created["run_id"])
    assert status["ok"] is True
    assert status["run"].state == "completed"

    events = service.events(run_id=created["run_id"])
    event_types = [event["event_type"] for event in events["events"]]
    assert "execution.started" in event_types
    assert "execution.step_completed" in event_types
    assert "run.completed" in event_types


def test_run_plan_cli_service_approve_reuses_auto_bound_skill(monkeypatch, tmp_path):
    _use_rule_fallback(monkeypatch)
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
    service = _service(tmp_path)
    created = service.create(
        task="上海按摩推荐",
        session_id="session_cli_auto_bound",
        source="chat",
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
        type(service.engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=fake_execute)
        ),
    )

    approved = service.action(
        run_id=created["run_id"],
        plan_id=created["plan_id"],
        version=created["plan_version"],
        action="approve",
    )

    assert approved["ok"] is True
    assert approved["run_state"] == "completed"
    assert approved["event_type"] == "plan.approved"


def test_run_plan_cli_service_unsupported_plan_surfaces_as_run_failure(monkeypatch, tmp_path):
    _use_rule_fallback(monkeypatch)
    service = _service(tmp_path)
    created = service.create(
        task="Create a CLI unsupported bridge case",
        session_id="session_cli_unsupported",
        source="chat",
    )
    _clear_run_skill(service, created["run_id"])

    async def should_not_run(**kwargs):
        raise AssertionError("unsupported plan must not reach execution")

    monkeypatch.setattr(
        type(service.engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=should_not_run)
        ),
    )

    approved = service.action(
        run_id=created["run_id"],
        plan_id=created["plan_id"],
        version=created["plan_version"],
        action="approve",
    )

    assert approved["ok"] is True
    assert approved["run_state"] == "failed"
    assert approved["run_stage"] == "complete"

    status = service.status(run_id=created["run_id"])
    assert status["run"].state == "failed"

    events = service.events(run_id=created["run_id"])
    failed = [event for event in events["events"] if event["event_type"] == "run.failed"][0]
    assert failed["payload"]["failure_category"] == "unsupported_plan"
    assert "execution.started" not in [event["event_type"] for event in events["events"]]


def test_run_plan_cli_service_runtime_failure_stays_in_existing_transport(monkeypatch, tmp_path):
    _use_rule_fallback(monkeypatch)
    service = _service(tmp_path)
    created = service.create(
        task="Create a CLI runtime failure case",
        session_id="session_cli_runtime_failure",
        source="chat",
    )
    _set_run_skill(service, created["run_id"])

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
        type(service.engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=fake_runtime_failure)
        ),
    )

    approved = service.action(
        run_id=created["run_id"],
        plan_id=created["plan_id"],
        version=created["plan_version"],
        action="approve",
    )

    assert approved["ok"] is True
    assert approved["run_state"] == "failed"
    assert approved["run_stage"] == "complete"
    assert approved["event_type"] == "plan.approved"

    events = service.events(run_id=created["run_id"])
    event_types = [event["event_type"] for event in events["events"]]
    assert "execution.started" in event_types
    assert "execution.step_failed" in event_types
    failed = [event for event in events["events"] if event["event_type"] == "run.failed"][0]
    assert failed["payload"]["failure_category"] == "runtime_failure"


def test_run_plan_cli_audit_exposes_additive_checkpoint_metadata(tmp_path, monkeypatch, capsys):
    _use_rule_fallback(monkeypatch)
    service = _service(tmp_path)
    created = service.create(
        task="Create a CLI audit checkpoint case",
        session_id="session_cli_audit",
        source="chat",
    )

    audit_code, audit_data = _run_cli(
        monkeypatch, capsys, tmp_path, "audit", "--run-id", created["run_id"]
    )

    assert audit_code == 0
    assert audit_data["ok"] is True
    assert audit_data["run_id"] == created["run_id"]
    assert isinstance(audit_data["checkpoints"], list)
    assert isinstance(audit_data["artifact_refs"], list)
    assert isinstance(audit_data["relation_refs"], list)


def test_run_plan_cli_recover_reuses_same_execution_bridge(monkeypatch, tmp_path, capsys):
    _use_rule_fallback(monkeypatch)
    service = _service(tmp_path)
    created = service.create(
        task="Recover a CLI checkpoint",
        session_id="session_cli_recover",
        source="chat",
    )
    _set_run_skill(service, created["run_id"])

    monkeypatch.setattr(
        type(service.engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(),
    )

    approved = service.action(
        run_id=created["run_id"],
        plan_id=created["plan_id"],
        version=created["plan_version"],
        action="approve",
    )
    assert approved["run_state"] == "failed"

    audit = service.audit(run_id=created["run_id"])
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
        type(service.engine),
        "_build_execution_bridge",
        lambda self: ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(candidate_executor=fake_execute)
        ),
    )

    recover_code, recover_data = _run_cli(
        monkeypatch,
        capsys,
        tmp_path,
        "recover",
        "--run-id",
        created["run_id"],
        "--checkpoint-id",
        checkpoint_id,
    )

    assert recover_code == 0
    assert recover_data["ok"] is True
    assert recover_data["run_state"] == "completed"
    assert recover_data["event_type"] == "checkpoint.recovered"


def test_run_plan_cli_returns_nonzero_json_errors(tmp_path, monkeypatch, capsys):
    missing_code, missing_data = _run_cli(
        monkeypatch, capsys, tmp_path, "status", "--run-id", "run_missing"
    )
    assert missing_code != 0
    assert missing_data["ok"] is False
    assert missing_data["error_type"] == "LookupError"

    create_code, create_data = _run_cli(
        monkeypatch, capsys, tmp_path, "create", "--task", "Create stale plan case"
    )
    assert create_code == 0
    stale_code, stale_data = _run_cli(
        monkeypatch,
        capsys,
        tmp_path,
        "action",
        "--run-id",
        create_data["run_id"],
        "--plan-id",
        create_data["plan_id"],
        "--version",
        "2",
        "--action",
        "approve",
    )
    assert stale_code != 0
    assert stale_data["ok"] is False
    assert stale_data["error_type"] == "ValueError"
    assert "stale plan version" in stale_data["error"]


def test_run_plan_cli_create_output_shape_remains_stable_if_plan_has_source_metadata(
    tmp_path, monkeypatch, capsys
):
    create_code, data = _run_cli(
        monkeypatch,
        capsys,
        tmp_path,
        "create",
        "--task",
        "Create a CLI compatibility verification plan",
    )

    assert create_code == 0
    assert set(data) == {
        "ok",
        "plan_id",
        "plan_version",
        "run_id",
        "run_stage",
        "run_state",
    }
