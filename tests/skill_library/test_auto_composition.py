import json

import pytest

from modules.orchestration.runtime.tools.skill_registry import (
    SecondLevelSkillAutoComposeCreateTool,
)
from modules.skill_lifecycle.skill_registry.auto_composition_service import (
    SecondLevelAutoCompositionPlanner,
    SecondLevelAutoCompositionService,
)
from shared.schemas.personal_space import (
    PersonalAssetFailure,
    PersonalAssetFailureStage,
    PersonalAssetResult,
    PersonalAssetStatus,
    PersonalSpaceSecondLevelSkillAsset,
)
from shared.schemas.second_level_auto_composition import (
    SecondLevelAutoCompositionFailure,
    SecondLevelAutoCompositionFailureStage,
    SecondLevelAutoCompositionResult,
    SecondLevelAutoCompositionStatus,
    SecondLevelCompositionPlan,
    SecondLevelSaveDecisionStatus,
)
from shared.schemas.second_level_skill import (
    SecondLevelExecutionPolicy,
    SecondLevelExecutionPolicyMode,
    SecondLevelFailureStage,
    SecondLevelFirstLevelSkillRef,
    SecondLevelSkillAssemblyResult,
    SecondLevelSkillDefinition,
    SecondLevelSkillExecutionResult,
    SecondLevelSkillFailure,
)
from shared.schemas.skill_acquisition import (
    PendingDependencyPlan,
    PendingRemoteCandidate,
    SkillAcquisitionResult,
    SkillAcquisitionStatus,
)
from shared.schemas.skill_manifest import SkillManifest
from shared.schemas.skill_source import SkillSourceType


class FakePlanner:
    def __init__(self, plan=None, exc=None):
        self._plan = plan or make_plan()
        self.exc = exc
        self.calls = []

    async def plan(self, request):
        self.calls.append(request)
        if self.exc:
            raise self.exc
        return self._plan


def test_llm_plan_normalization_drops_inconsistent_execution_policy():
    data = {
        "name": "广州天气调整",
        "user_goal": "整理广州天气并给出风险等级",
        "first_level_needs": [
            {"query": "weather forecast"},
            {"query": "risk summary"},
        ],
        "execution_policy": {
            "mode": "single_first_level_skill",
            "expected_first_level_skill_count": "1",
        },
    }

    normalized = SecondLevelAutoCompositionPlanner._normalize_llm_plan_data(data)
    plan = SecondLevelCompositionPlan.model_validate(normalized)

    assert "execution_policy" not in normalized
    assert plan.execution_policy.expected_first_level_skill_count == 2
    assert (
        plan.execution_policy.mode
        == SecondLevelExecutionPolicyMode.EXPLICIT_SEQUENTIAL_FIRST_LEVEL_SKILLS
    )


def make_plan(count: int = 1) -> SecondLevelCompositionPlan:
    needs = [
        {
            "query": f"weather forecast need {index}",
            "platform": "weather",
            "category": "forecast",
            "reason": "Need a reusable weather first-level skill.",
        }
        for index in range(count)
    ]
    policy_mode = (
        SecondLevelExecutionPolicyMode.SINGLE_FIRST_LEVEL_SKILL
        if count == 1
        else SecondLevelExecutionPolicyMode.EXPLICIT_SEQUENTIAL_FIRST_LEVEL_SKILLS
    )
    return SecondLevelCompositionPlan(
        name="Auto Weather Skill",
        description="Reusable weather forecast second-level skill",
        user_goal="Get weather forecasts",
        intent="weather_forecast",
        rationale="The need maps to a weather forecast capability.",
        first_level_needs=needs,
        execution_policy=SecondLevelExecutionPolicy(
            mode=policy_mode,
            expected_first_level_skill_count=count,
        ),
    )


def make_manifest(skill_id: str = "weather_forecast") -> SkillManifest:
    return SkillManifest(
        skill_id=skill_id,
        name="Weather Forecast",
        platform="weather",
        category="forecast",
        created_at="2026-04-24T00:00:00Z",
        updated_at="2026-04-24T00:00:00Z",
        source_type="local_factory",
        source_ref="test",
    )


def make_acquisition(
    status: SkillAcquisitionStatus = SkillAcquisitionStatus.LOCAL_HIT,
    skill_id: str = "weather_forecast",
) -> SkillAcquisitionResult:
    return SkillAcquisitionResult(
        status=status,
        skill_id=skill_id if status != SkillAcquisitionStatus.FAILED else "",
        manifest=make_manifest(skill_id) if status != SkillAcquisitionStatus.FAILED else None,
        source_type=SkillSourceType.LOCAL,
        source_ref="test",
        failure="no runnable skill" if status == SkillAcquisitionStatus.FAILED else "",
    )


def make_definition(skill_id: str = "weather_forecast") -> SecondLevelSkillDefinition:
    return SecondLevelSkillDefinition(
        second_level_skill_id="sls_auto_weather",
        name="Auto Weather Skill",
        description="Reusable weather forecast second-level skill",
        user_goal="Get weather forecasts",
        intent="weather_forecast",
        first_level_skill_refs=[
            SecondLevelFirstLevelSkillRef(
                skill_id=skill_id,
                name="Weather Forecast",
                platform="weather",
                category="forecast",
                source_type="local_factory",
                source_ref="test",
                acquisition_status="local_hit",
            )
        ],
        execution_policy=SecondLevelExecutionPolicy(
            mode=SecondLevelExecutionPolicyMode.SINGLE_FIRST_LEVEL_SKILL,
            expected_first_level_skill_count=1,
        ),
    )


def make_assembly() -> SecondLevelSkillAssemblyResult:
    return SecondLevelSkillAssemblyResult(
        definition=make_definition(),
        definition_path="/tmp/sls_auto_weather/definition.json",
        first_level_manifest=make_manifest(),
        first_level_manifests=[make_manifest()],
    )


def make_execution() -> SecondLevelSkillExecutionResult:
    return SecondLevelSkillExecutionResult(
        second_level_skill_id="sls_auto_weather",
        run_id="run_validation",
        first_level_skill_id="weather_forecast",
        first_level_skill_ids=["weather_forecast"],
        output_summary={"success": True},
    )


def make_asset() -> PersonalSpaceSecondLevelSkillAsset:
    return PersonalSpaceSecondLevelSkillAsset(
        asset_id="psa_auto_weather",
        user_id="user_auto",
        display_name="Auto Weather Skill",
        description="Reusable weather forecast second-level skill",
        tags=["weather"],
        status=PersonalAssetStatus.ACTIVE,
        source_second_level_skill_id="sls_auto_weather",
        source_run_id="run_source",
        assembly_run_id="run_validation",
    )


def build_service(
    *,
    planner=None,
    acquisition=None,
    assembly=None,
    execution=None,
    save=None,
    calls=None,
) -> SecondLevelAutoCompositionService:
    calls = calls if calls is not None else []

    async def acquire(request):
        calls.append(("acquire", request))
        return acquisition or make_acquisition()

    async def assemble(request):
        calls.append(("assemble", request))
        return assembly or make_assembly()

    async def execute(request):
        calls.append(("execute", request))
        return execution or make_execution()

    def save_asset(request):
        calls.append(("save", request))
        return save or PersonalAssetResult(asset=make_asset())

    return SecondLevelAutoCompositionService(
        planner=planner or FakePlanner(),
        acquire_first_level_skill=acquire,
        assemble_second_level_skill=assemble,
        execute_second_level_skill=execute,
        save_second_level_skill_asset=save_asset,
    )


@pytest.mark.asyncio
async def test_auto_composition_success_creates_validates_and_saves():
    calls = []
    service = build_service(calls=calls)

    result = await service.auto_compose(
        {
            "user_need": "Create a reusable weather forecast skill",
            "user_id": "user_auto",
            "validation_inputs": {"query": "Shanghai weather"},
            "auto_save": True,
            "tags": ["weather"],
            "source_run_id": "run_source",
        }
    )

    assert isinstance(result, SecondLevelAutoCompositionResult)
    assert result.status == SecondLevelAutoCompositionStatus.COMPLETED
    assert result.definition.second_level_skill_id == "sls_auto_weather"
    assert result.validation.run_id == "run_validation"
    assert result.save_decision.status == SecondLevelSaveDecisionStatus.SAVED
    assert result.personal_asset is not None
    assert result.personal_asset.source_second_level_skill_id == "sls_auto_weather"
    assert [name for name, _ in calls] == ["acquire", "assemble", "execute", "save"]
    assert {step.stage.value for step in result.explanation} >= {
        "planning",
        "first_level_acquisition",
        "assembly",
        "execution_validation",
        "save",
    }


@pytest.mark.asyncio
async def test_auto_composition_can_validate_without_saving():
    calls = []
    service = build_service(calls=calls)

    result = await service.auto_compose(
        {
            "user_need": "Create a reusable weather forecast skill",
            "user_id": "user_auto",
            "validation_inputs": {"query": "Shanghai weather"},
            "auto_save": False,
        }
    )

    assert isinstance(result, SecondLevelAutoCompositionResult)
    assert result.status == SecondLevelAutoCompositionStatus.VALIDATED_NOT_SAVED
    assert result.save_decision.status == SecondLevelSaveDecisionStatus.NOT_REQUESTED
    assert "save" not in [name for name, _ in calls]


@pytest.mark.asyncio
async def test_auto_composition_continues_with_local_create_fallback():
    service = build_service(
        acquisition=make_acquisition(SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK)
    )

    result = await service.auto_compose(
        {
            "user_need": "Create fallback weather skill",
            "user_id": "user_auto",
            "validation_inputs": {"query": "Shanghai weather"},
        }
    )

    assert isinstance(result, SecondLevelAutoCompositionResult)
    assert result.acquisition_results[0].status == SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK
    assert any(
        step.metadata.get("status") == "local_create_fallback"
        for step in result.explanation
    )


@pytest.mark.asyncio
async def test_auto_composition_stops_on_pending_confirmation_before_assembly():
    calls = []
    service = build_service(
        acquisition=make_acquisition(SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED),
        calls=calls,
    )

    result = await service.auto_compose(
        {"user_need": "Need remote weather skill", "user_id": "user_auto"}
    )

    assert isinstance(result, SecondLevelAutoCompositionFailure)
    assert result.stage == SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_PENDING
    assert [name for name, _ in calls] == ["acquire"]


@pytest.mark.asyncio
async def test_auto_composition_remote_confirmation_continuation_resumes_remaining_needs():
    calls = []

    async def acquire(request):
        data = request.model_dump(mode="json") if hasattr(request, "model_dump") else request
        calls.append(("acquire", data))
        if data.get("remote_confirmation") == "confirm":
            return make_acquisition(skill_id="remote_weather")
        if "weather forecast need 0" in data["query"]:
            return SkillAcquisitionResult(
                status=SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED,
                source_type=SkillSourceType.SKILLHUB,
                source_ref="remote/weather",
                pending_remote_candidate=PendingRemoteCandidate(
                    source_type=SkillSourceType.SKILLHUB,
                    source_ref="remote/weather",
                    name="Remote Weather",
                ),
            )
        return make_acquisition(skill_id="local_route")

    async def assemble(request):
        calls.append(("assemble", request))
        return make_assembly()

    async def execute(request):
        calls.append(("execute", request))
        return make_execution()

    service = SecondLevelAutoCompositionService(
        planner=FakePlanner(make_plan(2)),
        acquire_first_level_skill=acquire,
        assemble_second_level_skill=assemble,
        execute_second_level_skill=execute,
    )

    pending = await service.auto_compose(
        {
            "user_need": "Need weather and route planning",
            "user_id": "user_auto",
            "auto_save": False,
        }
    )
    assert isinstance(pending, SecondLevelAutoCompositionFailure)
    assert pending.stage == SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_PENDING
    continuation = pending.details["continuation"]
    continuation["pending_acquisition_request"]["remote_confirmation"] = "confirm"
    continuation["pending_acquisition_request"]["confirmed_source_type"] = "skillhub"
    continuation["pending_acquisition_request"]["confirmed_source_ref"] = "remote/weather"

    resumed = await service.auto_compose(
        {
            "user_need": "Need weather and route planning",
            "user_id": "user_auto",
            "auto_save": False,
            "continuation": continuation,
        }
    )

    assert isinstance(resumed, SecondLevelAutoCompositionResult)
    acquire_requests = [request for name, request in calls if name == "acquire"]
    assert len(acquire_requests) == 3
    assert acquire_requests[1]["remote_confirmation"] == "confirm"
    assert acquire_requests[2]["query"] == "weather forecast need 1"
    assert [name for name, _ in calls][-2:] == ["assemble", "execute"]


@pytest.mark.asyncio
async def test_auto_composition_dependency_confirmation_continuation_resumes_remaining_needs():
    calls = []

    async def acquire(request):
        data = request.model_dump(mode="json") if hasattr(request, "model_dump") else request
        calls.append(("acquire", data))
        if data.get("dependency_confirmation") == "confirm":
            return make_acquisition(skill_id="remote_weather")
        if "weather forecast need 0" in data["query"]:
            return SkillAcquisitionResult(
                status=SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED,
                skill_id="remote_weather",
                pending_dependency_plan=PendingDependencyPlan(
                    plan_id="dep-test",
                    skill_id="remote_weather",
                    dependencies=["agent-browser"],
                ),
            )
        return make_acquisition(skill_id="local_route")

    async def assemble(request):
        calls.append(("assemble", request))
        return make_assembly()

    async def execute(request):
        calls.append(("execute", request))
        return make_execution()

    service = SecondLevelAutoCompositionService(
        planner=FakePlanner(make_plan(2)),
        acquire_first_level_skill=acquire,
        assemble_second_level_skill=assemble,
        execute_second_level_skill=execute,
    )

    pending = await service.auto_compose(
        {
            "user_need": "Need weather and route planning",
            "user_id": "user_auto",
            "auto_save": False,
        }
    )
    assert isinstance(pending, SecondLevelAutoCompositionFailure)
    continuation = pending.details["continuation"]
    continuation["pending_acquisition_request"]["dependency_confirmation"] = "confirm"
    continuation["pending_acquisition_request"]["confirmed_dependency_plan_id"] = "dep-test"
    continuation["pending_acquisition_request"]["confirmed_skill_id"] = "remote_weather"

    resumed = await service.auto_compose(
        {
            "user_need": "Need weather and route planning",
            "user_id": "user_auto",
            "auto_save": False,
            "continuation": continuation,
        }
    )

    assert isinstance(resumed, SecondLevelAutoCompositionResult)
    acquire_requests = [request for name, request in calls if name == "acquire"]
    assert acquire_requests[1]["dependency_confirmation"] == "confirm"
    assert acquire_requests[2]["query"] == "weather forecast need 1"
    assert [name for name, _ in calls][-2:] == ["assemble", "execute"]


@pytest.mark.asyncio
async def test_auto_composition_adjusts_policy_when_acquisition_dedupes_skills():
    captured = {}
    acquisitions = [
        make_acquisition(skill_id="local_travel"),
        make_acquisition(skill_id="local_travel"),
        make_acquisition(skill_id="weather_forecast"),
    ]

    async def acquire(request):
        return acquisitions.pop(0)

    async def assemble(request):
        captured["policy"] = request.execution_policy
        return make_assembly()

    service = SecondLevelAutoCompositionService(
        planner=FakePlanner(make_plan(3)),
        acquire_first_level_skill=acquire,
        assemble_second_level_skill=assemble,
        execute_second_level_skill=lambda request: make_execution(),
    )

    result = await service.auto_compose(
        {
            "user_need": "Need local travel data, weather, and route planning",
            "user_id": "user_auto",
            "auto_save": False,
        }
    )

    assert isinstance(result, SecondLevelAutoCompositionResult)
    assert captured["policy"].expected_first_level_skill_count == 2
    assert (
        captured["policy"].mode
        == SecondLevelExecutionPolicyMode.EXPLICIT_SEQUENTIAL_FIRST_LEVEL_SKILLS
    )


@pytest.mark.asyncio
async def test_auto_composition_stops_on_acquisition_failure_before_assembly():
    calls = []
    service = build_service(
        acquisition=make_acquisition(SkillAcquisitionStatus.FAILED),
        calls=calls,
    )

    result = await service.auto_compose(
        {"user_need": "Need unavailable skill", "user_id": "user_auto"}
    )

    assert isinstance(result, SecondLevelAutoCompositionFailure)
    assert result.stage == SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_FAILED
    assert [name for name, _ in calls] == ["acquire"]


@pytest.mark.asyncio
async def test_auto_composition_reports_llm_unavailable_and_invalid_plan():
    unavailable = build_service(planner=FakePlanner(exc=RuntimeError("missing key")))
    unavailable_result = await unavailable.auto_compose(
        {"user_need": "Need weather", "user_id": "user_auto"}
    )
    assert isinstance(unavailable_result, SecondLevelAutoCompositionFailure)
    assert unavailable_result.stage == SecondLevelAutoCompositionFailureStage.LLM_UNAVAILABLE

    invalid = build_service(planner=FakePlanner(exc=ValueError("invalid json")))
    invalid_result = await invalid.auto_compose(
        {"user_need": "Need weather", "user_id": "user_auto"}
    )
    assert isinstance(invalid_result, SecondLevelAutoCompositionFailure)
    assert invalid_result.stage == SecondLevelAutoCompositionFailureStage.PLANNING_FAILED


@pytest.mark.asyncio
async def test_auto_composition_maps_assembly_execution_and_save_failures():
    assembly_failed = build_service(
        assembly=SecondLevelSkillFailure(
            stage=SecondLevelFailureStage.FIRST_LEVEL_VALIDATION_FAILED,
            error_code="FIRST_LEVEL_SKILL_NOT_RUNNABLE",
            message="not runnable",
            recoverable=True,
        )
    )
    assembly_result = await assembly_failed.auto_compose(
        {"user_need": "Need weather", "user_id": "user_auto"}
    )
    assert isinstance(assembly_result, SecondLevelAutoCompositionFailure)
    assert assembly_result.stage == SecondLevelAutoCompositionFailureStage.DEFINITION_INVALID

    calls = []
    execution_failed = build_service(
        execution=SecondLevelSkillFailure(
            stage=SecondLevelFailureStage.EXECUTION_FAILED,
            error_code="FIRST_LEVEL_EXECUTION_FAILED",
            message="execution failed",
            recoverable=True,
        ),
        calls=calls,
    )
    execution_result = await execution_failed.auto_compose(
        {"user_need": "Need weather", "user_id": "user_auto"}
    )
    assert isinstance(execution_result, SecondLevelAutoCompositionFailure)
    assert execution_result.stage == SecondLevelAutoCompositionFailureStage.EXECUTION_VALIDATION_FAILED
    assert "save" not in [name for name, _ in calls]
    assert execution_result.save_decision is not None
    assert (
        execution_result.save_decision.status
        == SecondLevelSaveDecisionStatus.SKIPPED_DUE_TO_VALIDATION_FAILURE
    )

    save_failed = build_service(
        save=PersonalAssetFailure(
            stage=PersonalAssetFailureStage.PERSISTENCE_FAILED,
            error_code="PERSONAL_SPACE_SAVE_FAILED",
            message="save failed",
            recoverable=True,
        )
    )
    save_result = await save_failed.auto_compose(
        {"user_need": "Need weather", "user_id": "user_auto"}
    )
    assert isinstance(save_result, SecondLevelAutoCompositionFailure)
    assert save_result.stage == SecondLevelAutoCompositionFailureStage.SAVE_FAILED
    assert save_result.definition is not None
    assert save_result.validation is not None
    assert save_result.save_decision is not None
    assert save_result.save_decision.status == SecondLevelSaveDecisionStatus.FAILED


@pytest.mark.asyncio
async def test_runtime_tool_delegates_to_public_auto_composition(monkeypatch):
    async def fake_auto_compose(request):
        assert request["user_need"] == "Need weather"
        return SecondLevelAutoCompositionResult(
            status=SecondLevelAutoCompositionStatus.VALIDATED_NOT_SAVED,
            plan=make_plan(),
            acquisition_results=[make_acquisition()],
            definition=make_definition(),
            validation=make_execution(),
            save_decision={
                "status": "not_requested",
                "should_save": False,
                "reason": "test",
            },
        )

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.skill_registry.auto_compose_second_level_skill",
        fake_auto_compose,
    )

    tool = SecondLevelSkillAutoComposeCreateTool()
    response = await tool.execute(
        user_need="Need weather",
        user_id="user_auto",
        auto_save=False,
        validation_inputs={"query": "Shanghai weather"},
    )

    assert response.success is True
    payload = json.loads(response.output)
    assert payload["status"] == "validated_not_saved"
    assert payload["definition"]["second_level_skill_id"] == "sls_auto_weather"
