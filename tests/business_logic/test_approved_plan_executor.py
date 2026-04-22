from modules.business_logic.models import ExecutionResult
from modules.business_logic.services.approved_plan_executor import (
    ApprovedPlanExecutionTranslation,
    ApprovedPlanExecutor,
)
from modules.data_ingest.core.models import Category, DataResult, Platform
from shared.schemas.run import (
    ExecutionBridgeFailureCategory,
    Plan,
    PlanStatus,
    PlanStep,
    Run,
    RunStage,
    RunState,
    SharedContext,
)


def _approved_run(skill_id: str | None = "skills/default/meituan-travel") -> Run:
    return Run(
        run_id="run_approved",
        entry_type="api",
        second_level_skill_id=skill_id,
        goal="Find a hotel option for tomorrow night",
        status=RunState.waiting_input,
        stage=RunStage.plan_build,
        shared_context=SharedContext(
            goal="Find a hotel option for tomorrow night",
            plan_summary="Use the travel skill to fetch one result.",
            used_skills=[],
        ),
    )


def _approved_plan() -> Plan:
    return Plan(
        plan_id="plan_approved",
        run_id="run_approved",
        version=1,
        status=PlanStatus.approved,
        summary="Use the travel skill to fetch one result.",
        steps=[PlanStep(step_id="step_1", title="Fetch hotel option")],
    )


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


def test_translate_maps_approved_plan_to_existing_executor_inputs():
    executor = ApprovedPlanExecutor()

    translation = executor.translate(run=_approved_run(), plan=_approved_plan())

    assert isinstance(translation, ApprovedPlanExecutionTranslation)
    assert translation.skill_candidate.skill_id == "skills/default/meituan-travel"
    assert translation.task_id == "run_approved"
    assert "Find a hotel option for tomorrow night" in translation.request
    assert "Use the travel skill to fetch one result." in translation.request
    assert "Fetch hotel option" in translation.request
    assert translation.step_id == "exec_step_1"
    assert translation.plan_step_id == "step_1"


def test_execute_returns_bridge_unavailable_without_execution_dependency():
    executor = ApprovedPlanExecutor()

    result = executor.execute(run=_approved_run(), plan=_approved_plan())

    assert result.started is False
    assert result.completed is False
    assert (
        result.failure_category
        == ExecutionBridgeFailureCategory.bridge_unavailable
    )


def test_execute_returns_unsupported_plan_for_unmapped_input():
    async def should_not_run(**kwargs):
        raise AssertionError("unsupported plans must not reach execution")

    executor = ApprovedPlanExecutor(candidate_executor=should_not_run)
    unsupported_run = _approved_run(skill_id=None)
    unsupported_run.shared_context.used_skills = ["skill_a", "skill_b"]

    result = executor.execute(run=unsupported_run, plan=_approved_plan())

    assert result.started is False
    assert result.completed is False
    assert result.failure_category == ExecutionBridgeFailureCategory.unsupported_plan
    assert "single reusable skill" in (result.failure_summary or "")


def test_execute_returns_privacy_safe_runtime_failure():
    async def fake_execute(**kwargs):
        return (
            ExecutionResult(
                success=False,
                error_code="SKILL_EXECUTION_FAILED",
                summary="raw workflow trace /Users/private/sk-123456789",
                payload={"exception": "do not leak"},
            ),
            None,
        )

    executor = ApprovedPlanExecutor(candidate_executor=fake_execute)

    result = executor.execute(run=_approved_run(), plan=_approved_plan())

    assert result.started is True
    assert result.completed is False
    assert result.failure_category == ExecutionBridgeFailureCategory.runtime_failure
    assert result.failure_summary is not None
    assert "/Users/" not in result.failure_summary
    assert "sk-123456789" not in result.failure_summary


def test_execute_returns_minimal_success_result():
    async def fake_execute(**kwargs):
        return (
            ExecutionResult(
                success=True,
                summary="Executed approved skill candidate successfully.",
                payload={"skill_id": "skills/default/meituan-travel"},
            ),
            _data_result(kwargs["request"]),
        )

    executor = ApprovedPlanExecutor(candidate_executor=fake_execute)

    result = executor.execute(run=_approved_run(), plan=_approved_plan())

    assert result.started is True
    assert result.completed is True
    assert result.failure_category is None
    assert result.step_results[0].status == "completed"
    assert result.result_summary == {
        "skill_id": "skills/default/meituan-travel",
        "record_count": 0,
        "platform": "meituan",
        "category": "hotel",
    }
