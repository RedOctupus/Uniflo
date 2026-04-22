import json

import pytest

from modules.audit_trace.store.run_store import RunStore
from modules.business_logic.models import ExecutionResult, SkillCandidate
from modules.business_logic.models.skill_route import SkillSelectionOutcome
from modules.business_logic.services.approved_plan_executor import (
    ApprovedPlanExecutionResult,
    ApprovedPlanExecutor,
)
from modules.business_logic.services import run_skill_selector as run_skill_selector_module
from modules.business_logic.services.planner_llm import PlannerLLMClient, PlannerLLMError
from modules.data_ingest.core.models import Category, DataResult, Platform
from modules.orchestration.run.execution_bridge import ApprovedPlanExecutionBridge
from modules.orchestration.run.engine import RunEngine
from shared.schemas.run import (
    AuditRelationType,
    ExecutionBridgeFailureCategory,
    PlanAction,
    PlanActionRequest,
    PlannerFallbackReason,
    PlanStep,
    PlanStatus,
    RunEventType,
    SkillSelectionFailureCategory,
)
from shared.schemas.skill_manifest import SkillManifest, SkillStatus


def _engine(tmp_path):
    return RunEngine(RunStore(tmp_path / "runs.db"))


def _create_run_and_plan(engine: RunEngine):
    result = engine.create_run_for_task(
        "Prepare a backend-first plan action test", session_id="session_actions"
    )
    return result["run"], result["plan"]


def _request(run_id: str, plan_id: str, version: int, action: PlanAction, reason=None):
    return PlanActionRequest(
        run_id=run_id,
        plan_id=plan_id,
        version=version,
        action=action,
        reason=reason,
        requested_by="tester",
    )


def _approved_context(engine: RunEngine):
    run, plan = _create_run_and_plan(engine)
    engine.store.update_plan_status(plan.plan_id, PlanStatus.approved)
    approved_plan = engine.store.get_plan(plan.plan_id)
    assert approved_plan is not None
    return engine.get_run(run.run_id), approved_plan


def _data_result(query: str) -> DataResult:
    return DataResult(
        batch_id="batch_1",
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


def test_approve_marks_plan_and_hands_run_to_execution(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    class SuccessBridge:
        def start(self, *, run, plan):
            return ApprovedPlanExecutionResult(started=True, completed=False)

    engine._build_execution_bridge = lambda: SuccessBridge()  # type: ignore[method-assign]

    result = engine.apply_plan_action(
        _request(run.run_id, plan.plan_id, plan.version, PlanAction.approve)
    )

    assert result["plan"].status == PlanStatus.approved
    assert result["run"].state == "running"
    assert result["run"].stage == "execute"
    assert result["event"]["event_type"] == RunEventType.plan_approved.value

    events = engine.get_run_events(run.run_id)
    event_types = [event["event_type"] for event in events]
    assert RunEventType.plan_action_requested.value in event_types
    assert RunEventType.plan_approved.value in event_types


def test_create_run_auto_binds_skill_and_records_selector_audit(tmp_path, monkeypatch):
    engine = _engine(tmp_path)
    monkeypatch.setattr(
        run_skill_selector_module,
        "list_skill_manifests",
        lambda **filters: [
            _manifest(
                skill_id="skills/default/meituan-travel",
                platform="meituan",
                category="food",
                description="Local travel and leisure skill.",
            ),
            _manifest(
                skill_id="skills/user/weather_forecast_test-skill",
                platform="weather",
                category="forecast",
                description="Weather only.",
            ),
        ],
    )

    result = engine.create_run_for_task(
        "上海按摩推荐",
        session_id="session_selector_success",
    )

    stored_run = engine.get_run(result["run"].run_id)
    assert stored_run is not None
    assert stored_run.second_level_skill_id == "skills/default/meituan-travel"
    assert result["run"].state == "awaiting_confirmation"
    assert result["run"].stage == "confirm"
    assert result["plan"].status == PlanStatus.awaiting_confirmation

    events = engine.get_run_events(stored_run.run_id)
    event_types = [event["event_type"] for event in events]
    assert RunEventType.skill_selection_succeeded.value in event_types
    assert RunEventType.run_skill_bound.value in event_types

    selection_event = [
        event
        for event in events
        if event["event_type"] == RunEventType.skill_selection_succeeded.value
    ][0]
    assert selection_event["payload"]["selected_skill_id"] == (
        "skills/default/meituan-travel"
    )

    relations = engine.store.list_audit_relation_refs(stored_run.run_id)
    assert any(relation.relation_type == AuditRelationType.uses_skill for relation in relations)


def test_create_run_auto_binds_meituan_for_multi_need_local_life_query(tmp_path):
    engine = _engine(tmp_path)

    created = engine.create_run_for_task(
        "请直接使用美团真实数据查询上海静安寺附近适合约会的餐厅团购，返回名称、价格、评分和套餐信息",
        session_id="session_selector_real_shape",
    )
    run_id = created["run"].run_id
    stored_run = engine.get_run(run_id)
    assert stored_run is not None
    assert stored_run.second_level_skill_id == "skills/default/meituan-travel"

    async def fake_execute(
        *, skill_candidate: SkillCandidate, task_id: str, request: str
    ):
        assert skill_candidate.skill_id == "skills/default/meituan-travel"
        assert task_id == run_id
        assert "餐厅团购" in request
        return (
            ExecutionResult(
                success=True,
                summary="Executed approved skill candidate successfully.",
                payload={"skill_id": skill_candidate.skill_id},
            ),
            _data_result(request),
        )

    engine._build_execution_bridge = lambda: ApprovedPlanExecutionBridge(  # type: ignore[method-assign]
        ApprovedPlanExecutor(candidate_executor=fake_execute)
    )

    approved = engine.apply_plan_action(
        _request(run_id, created["plan"].plan_id, created["plan"].version, PlanAction.approve)
    )

    assert approved["run"].state == "completed"
    assert approved["run"].stage == "complete"


@pytest.mark.parametrize(
    "failure_category",
    [
        SkillSelectionFailureCategory.no_skill_match,
        SkillSelectionFailureCategory.ambiguous_skill_match,
        SkillSelectionFailureCategory.unsupported_for_execution,
    ],
)
def test_create_run_records_selector_failure_categories_auditably(
    tmp_path, monkeypatch, failure_category
):
    engine = _engine(tmp_path)

    monkeypatch.setattr(
        run_skill_selector_module.RunSkillSelectorService,
        "select_for_run",
        classmethod(
            lambda cls, **kwargs: SkillSelectionOutcome(
                selected=False,
                failure_category=failure_category,
                reason_summary=f"{failure_category.value} recorded safely.",
                candidate_summaries=[],
            )
        ),
    )

    result = engine.create_run_for_task(
        "Prepare a backend-first plan action test",
        session_id="session_selector_failure",
    )

    stored_run = engine.get_run(result["run"].run_id)
    assert stored_run is not None
    assert stored_run.second_level_skill_id is None
    assert result["run"].state == "awaiting_confirmation"
    assert result["run"].stage == "confirm"

    failed_events = [
        event
        for event in engine.get_run_events(stored_run.run_id)
        if event["event_type"] == RunEventType.skill_selection_failed.value
    ]
    assert len(failed_events) == 1
    assert failed_events[0]["payload"]["failure_category"] == failure_category.value
    assert engine.store.list_audit_relation_refs(stored_run.run_id)[0].relation_type == (
        AuditRelationType.has_plan
    )


@pytest.mark.parametrize(
    ("failure_category", "started"),
    [
        (ExecutionBridgeFailureCategory.bridge_unavailable, False),
        (ExecutionBridgeFailureCategory.unsupported_plan, False),
        (ExecutionBridgeFailureCategory.runtime_failure, True),
    ],
)
def test_approve_routes_bridge_failures_to_explicit_failed_terminal_state(
    tmp_path, failure_category, started
):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    class FailingBridge:
        def start(self, *, run, plan):
            return ApprovedPlanExecutionResult(
                started=started,
                completed=False,
                failure_category=failure_category,
                failure_summary="Bridge failed safely.",
            )

    engine._build_execution_bridge = lambda: FailingBridge()  # type: ignore[method-assign]

    result = engine.apply_plan_action(
        _request(run.run_id, plan.plan_id, plan.version, PlanAction.approve)
    )

    assert result["plan"].status == PlanStatus.approved
    assert result["run"].state == "failed"
    assert result["run"].stage == "complete"
    failed_events = [
        event
        for event in engine.get_run_events(run.run_id)
        if event["event_type"] == RunEventType.run_failed.value
    ]
    assert len(failed_events) == 1
    assert failed_events[0]["payload"]["failure_category"] == failure_category.value


def test_approved_bridge_supports_minimal_execution_start(tmp_path):
    engine = _engine(tmp_path)
    run, approved_plan = _approved_context(engine)

    async def fake_execute(*, skill_candidate: SkillCandidate, task_id: str, request: str):
        assert skill_candidate.skill_id == "skills/default/meituan-travel"
        assert task_id == run.run_id
        assert run.goal in request
        assert approved_plan.summary in request
        assert approved_plan.steps[0].title in request
        return (
            ExecutionResult(
                success=True,
                summary="Executed approved skill candidate successfully.",
                payload={"skill_id": skill_candidate.skill_id},
            ),
            _data_result(request),
        )

    run.second_level_skill_id = "skills/default/meituan-travel"
    bridge = ApprovedPlanExecutionBridge(
        ApprovedPlanExecutor(candidate_executor=fake_execute)
    )

    result = bridge.start(run=run, plan=approved_plan)

    assert result.started is True
    assert result.completed is True
    assert result.failure_category is None
    assert result.step_results[0].plan_step_id == approved_plan.steps[0].step_id
    assert result.result_summary == {
        "skill_id": "skills/default/meituan-travel",
        "record_count": 0,
        "platform": "meituan",
        "category": "hotel",
    }


def test_approve_reuses_auto_bound_skill_without_manual_run_mutation(
    tmp_path, monkeypatch
):
    engine = _engine(tmp_path)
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
    created = engine.create_run_for_task(
        "上海按摩推荐",
        session_id="session_auto_binding",
    )
    run_id = created["run"].run_id
    stored_run = engine.get_run(run_id)
    assert stored_run is not None
    assert stored_run.second_level_skill_id == "skills/default/meituan-travel"

    async def fake_execute(*, skill_candidate: SkillCandidate, task_id: str, request: str):
        assert skill_candidate.skill_id == "skills/default/meituan-travel"
        assert task_id == run_id
        return (
            ExecutionResult(
                success=True,
                summary="Executed approved skill candidate successfully.",
                payload={"skill_id": skill_candidate.skill_id},
            ),
            _data_result(request),
        )

    engine._build_execution_bridge = lambda: ApprovedPlanExecutionBridge(  # type: ignore[method-assign]
        ApprovedPlanExecutor(candidate_executor=fake_execute)
    )

    result = engine.apply_plan_action(
        _request(run_id, created["plan"].plan_id, created["plan"].version, PlanAction.approve)
    )

    assert result["run"].state == "completed"
    assert result["run"].stage == "complete"


def test_replan_clears_previous_binding_when_new_selection_fails(tmp_path, monkeypatch):
    engine = _engine(tmp_path)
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
    created = engine.create_run_for_task(
        "上海按摩推荐",
        session_id="session_replan_binding",
    )
    run_id = created["run"].run_id
    stored_run = engine.get_run(run_id)
    assert stored_run is not None
    assert stored_run.second_level_skill_id == "skills/default/meituan-travel"

    monkeypatch.setattr(
        run_skill_selector_module.RunSkillSelectorService,
        "select_for_run",
        classmethod(
            lambda cls, **kwargs: SkillSelectionOutcome(
                selected=False,
                failure_category=SkillSelectionFailureCategory.unsupported_for_execution,
                reason_summary="Current plan now needs more than one skill.",
                candidate_summaries=[],
            )
        ),
    )

    result = engine.apply_plan_action(
        _request(
            run_id,
            created["plan"].plan_id,
            created["plan"].version,
            PlanAction.replan,
            reason="Expand into a larger multi-part request",
        )
    )

    latest_run = engine.get_run(run_id)
    assert latest_run is not None
    assert latest_run.second_level_skill_id is None
    assert result["run"].state == "awaiting_confirmation"
    assert result["run"].stage == "confirm"

    events = engine.get_run_events(run_id)
    failed_events = [
        event
        for event in events
        if event["event_type"] == RunEventType.skill_selection_failed.value
    ]
    cleared_events = [
        event
        for event in events
        if event["event_type"] == RunEventType.run_skill_binding_cleared.value
    ]
    assert failed_events[-1]["payload"]["failure_category"] == (
        SkillSelectionFailureCategory.unsupported_for_execution.value
    )
    assert cleared_events[-1]["payload"]["previous_skill_id"] == (
        "skills/default/meituan-travel"
    )


def test_approved_bridge_returns_bridge_unavailable_without_adapter(tmp_path):
    engine = _engine(tmp_path)
    run, approved_plan = _approved_context(engine)
    run.second_level_skill_id = "skills/default/meituan-travel"

    result = ApprovedPlanExecutionBridge().start(run=run, plan=approved_plan)

    assert result.started is False
    assert result.completed is False
    assert (
        result.failure_category
        == ExecutionBridgeFailureCategory.bridge_unavailable
    )


def test_approved_bridge_returns_unsupported_plan_for_unmapped_context(tmp_path):
    engine = _engine(tmp_path)
    run, approved_plan = _approved_context(engine)
    run.second_level_skill_id = None
    run.shared_context.used_skills = []
    approved_plan.steps.append(PlanStep(step_id="step_2", title="Another step"))

    async def should_not_run(**kwargs):
        raise AssertionError("unsupported plans must not reach execution")

    bridge = ApprovedPlanExecutionBridge(
        ApprovedPlanExecutor(candidate_executor=should_not_run)
    )

    result = bridge.start(run=run, plan=approved_plan)

    assert result.started is False
    assert result.completed is False
    assert result.failure_category == ExecutionBridgeFailureCategory.unsupported_plan


def test_approved_bridge_returns_runtime_failure_for_executor_error(tmp_path):
    engine = _engine(tmp_path)
    run, approved_plan = _approved_context(engine)
    run.second_level_skill_id = "skills/default/meituan-travel"

    async def failing_execute(**kwargs):
        return (
            ExecutionResult(
                success=False,
                error_code="SKILL_EXECUTION_FAILED",
                summary="internal runtime blew up with /Users/secret/sk-123456789",
                payload={"exception": "private runtime detail"},
            ),
            None,
        )

    bridge = ApprovedPlanExecutionBridge(
        ApprovedPlanExecutor(candidate_executor=failing_execute)
    )

    result = bridge.start(run=run, plan=approved_plan)

    assert result.started is True
    assert result.completed is False
    assert result.failure_category == ExecutionBridgeFailureCategory.runtime_failure
    assert "/Users/" not in (result.failure_summary or "")
    assert "sk-123456789" not in (result.failure_summary or "")
    assert result.failure_summary is not None


def test_reject_marks_plan_cancelled_run_and_records_reason_summary(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    result = engine.apply_plan_action(
        _request(
            run.run_id,
            plan.plan_id,
            plan.version,
            PlanAction.reject,
            reason="  Not the right direction. Please stop.  ",
        )
    )

    assert result["plan"].status == PlanStatus.rejected
    assert result["run"].state == "cancelled"
    assert result["run"].stage == "complete"
    assert result["event"]["event_type"] == RunEventType.plan_rejected.value

    rejected_event = [
        event
        for event in engine.get_run_events(run.run_id)
        if event["event_type"] == RunEventType.plan_rejected.value
    ][0]
    assert rejected_event["payload"]["reason_summary"] == (
        "Not the right direction. Please stop."
    )


def test_replan_supersedes_old_plan_and_returns_new_awaiting_plan(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    result = engine.apply_plan_action(
        _request(
            run.run_id,
            plan.plan_id,
            plan.version,
            PlanAction.replan,
            reason="Add API verification details",
        )
    )

    old_plan = engine.store.get_plan(plan.plan_id)
    assert old_plan is not None
    assert old_plan.status == PlanStatus.superseded
    assert old_plan.superseded_by_plan_id == result["plan"].plan_id
    assert result["plan"].version == plan.version + 1
    assert result["plan"].supersedes_plan_id == plan.plan_id
    assert result["plan"].status == PlanStatus.awaiting_confirmation
    assert result["run"].state == "awaiting_confirmation"
    assert result["run"].stage == "confirm"
    assert result["event"]["event_type"] == RunEventType.plan_replanned.value


def test_replan_uses_llm_planner_and_preserves_supersession_fields(tmp_path, monkeypatch):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    def fake_generate_plan_text(self, planner_input):
        assert planner_input.mode == "replan"
        assert planner_input.previous_plan_id == plan.plan_id
        assert planner_input.previous_plan_version == plan.version
        assert planner_input.previous_plan_summary is not None
        assert "Prepare a backend-first plan action test" in planner_input.task
        assert planner_input.replan_reason_summary == "Add API verification details"
        return json.dumps(
            {
                "summary": "Replanned task-specific backend verification plan",
                "steps": [
                    {"title": "Refine API verification scope", "depends_on": []},
                    {"title": "Add confirmation checkpoints", "depends_on": ["1"]},
                ],
                "risks": ["User-facing API assertions may need updates."],
            }
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    result = engine.apply_plan_action(
        _request(
            run.run_id,
            plan.plan_id,
            plan.version,
            PlanAction.replan,
            reason="Add API verification details",
        )
    )

    old_plan = engine.store.get_plan(plan.plan_id)
    assert old_plan is not None
    assert old_plan.status == PlanStatus.superseded
    assert result["plan"].version == plan.version + 1
    assert result["plan"].supersedes_plan_id == plan.plan_id
    assert result["plan"].planner_mode.value == "llm"
    assert result["plan"].summary == "Replanned task-specific backend verification plan"

    replanned_event = [
        event
        for event in engine.get_run_events(run.run_id)
        if event["event_type"] == RunEventType.plan_replanned.value
    ][0]
    assert replanned_event["payload"]["planner_mode"] == "llm"
    assert replanned_event["payload"]["planner_fallback_reason"] is None


@pytest.mark.parametrize(
    ("fake_output", "reason"),
    [
        ("not-json", PlannerFallbackReason.invalid_json),
        (PlannerLLMError(PlannerFallbackReason.model_error, "provider error"), PlannerFallbackReason.model_error),
        (PlannerLLMError(PlannerFallbackReason.missing_config, "missing config"), PlannerFallbackReason.missing_config),
    ],
)
def test_replan_fallback_preserves_supersession_and_safe_markers(
    tmp_path, monkeypatch, fake_output, reason
):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    def fake_generate_plan_text(self, planner_input):
        assert planner_input.mode == "replan"
        if isinstance(fake_output, Exception):
            raise fake_output
        return fake_output

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    result = engine.apply_plan_action(
        _request(
            run.run_id,
            plan.plan_id,
            plan.version,
            PlanAction.replan,
            reason="Tighten API assertions",
        )
    )

    old_plan = engine.store.get_plan(plan.plan_id)
    assert old_plan is not None
    assert old_plan.status == PlanStatus.superseded
    assert result["plan"].version == plan.version + 1
    assert result["plan"].supersedes_plan_id == plan.plan_id
    assert result["plan"].planner_mode.value == "rule_fallback"
    assert result["plan"].planner_fallback_reason == reason

    replanned_event = [
        event
        for event in engine.get_run_events(run.run_id)
        if event["event_type"] == RunEventType.plan_replanned.value
    ][0]
    assert replanned_event["payload"]["planner_mode"] == "rule_fallback"
    assert replanned_event["payload"]["planner_fallback_reason"] == reason.value


def test_plan_action_rejects_stale_version_without_mutation(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    with pytest.raises(ValueError, match="stale plan version"):
        engine.apply_plan_action(
            _request(run.run_id, plan.plan_id, plan.version + 1, PlanAction.approve)
        )

    stored_plan = engine.store.get_plan(plan.plan_id)
    assert stored_plan is not None
    assert stored_plan.status == PlanStatus.awaiting_confirmation
    assert RunEventType.plan_action_requested.value not in [
        event["event_type"] for event in engine.get_run_events(run.run_id)
    ]


def test_plan_action_rejects_mismatched_run_and_plan_without_mutation(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)
    other_run, _ = _create_run_and_plan(engine)

    with pytest.raises(ValueError, match="plan_id does not belong to run_id"):
        engine.apply_plan_action(
            _request(other_run.run_id, plan.plan_id, plan.version, PlanAction.approve)
        )

    stored_plan = engine.store.get_plan(plan.plan_id)
    assert stored_plan is not None
    assert stored_plan.status == PlanStatus.awaiting_confirmation


def test_duplicate_plan_action_returns_conflict_without_second_mutation(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)
    engine.apply_plan_action(
        _request(run.run_id, plan.plan_id, plan.version, PlanAction.approve)
    )
    event_count = len(engine.get_run_events(run.run_id))

    with pytest.raises(ValueError, match="not valid for status approved"):
        engine.apply_plan_action(
            _request(run.run_id, plan.plan_id, plan.version, PlanAction.approve)
        )

    assert len(engine.get_run_events(run.run_id)) == event_count


def test_edit_action_is_explicitly_deferred_without_mutation(tmp_path):
    engine = _engine(tmp_path)
    run, plan = _create_run_and_plan(engine)

    with pytest.raises(NotImplementedError, match="deferred"):
        engine.apply_plan_action(
            _request(run.run_id, plan.plan_id, plan.version, PlanAction.edit)
        )

    stored_plan = engine.store.get_plan(plan.plan_id)
    stored_run = engine.get_run(run.run_id)
    assert stored_plan is not None
    assert stored_run is not None
    assert stored_plan.status == PlanStatus.awaiting_confirmation
    assert stored_run.status.value == "waiting_input"
