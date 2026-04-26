from __future__ import annotations

import json

import pytest

from modules.orchestration.agents.manus import Manus
from modules.orchestration.runtime.tools import skill_registry
from modules.orchestration.runtime.tools.skill_registry import (
    NaturalLanguageInteractionRouteTool,
)
from modules.skill_lifecycle.skill_registry.natural_language_routing_service import (
    NaturalLanguageRoutingService,
)
from shared.schemas.natural_language_routing import (
    ConstraintMatchDecision,
    NaturalLanguageClassificationDecision,
    NaturalLanguageClassifierSource,
    NaturalLanguageNextAction,
    NaturalLanguageRouteResult,
    NaturalLanguageRouteStatus,
    NaturalLanguageRouteType,
    SecondLevelCandidateSource,
)
from shared.schemas.personal_space import (
    PersonalAssetListResult,
    PersonalAssetStatus,
    PersonalSpaceSecondLevelSkillAsset,
)
from shared.schemas.second_level_auto_composition import (
    SecondLevelAutoCompositionFailure,
    SecondLevelAutoCompositionFailureStage,
    SecondLevelAutoCompositionResult,
    SecondLevelAutoCompositionStatus,
    SecondLevelCompositionPlan,
)
from shared.schemas.second_level_skill import (
    SecondLevelExecutionPolicy,
    SecondLevelExecutionPolicyMode,
    SecondLevelFirstLevelSkillRef,
    SecondLevelSkillDefinition,
    SecondLevelSkillExecutionResult,
)
from shared.schemas.skill_acquisition import SkillAcquisitionResult, SkillAcquisitionStatus
from shared.schemas.skill_manifest import SkillManifest


def _test_route_type(text: str) -> NaturalLanguageRouteType:
    compact = text.lower()
    if any(term in compact for term in ["你好", "hello", "thanks", "谢谢"]):
        return NaturalLanguageRouteType.CHAT_ONLY
    if compact.strip() in {"帮我处理一下", "帮我安排一下"}:
        return NaturalLanguageRouteType.CLARIFICATION_REQUIRED
    if any(term in compact for term in ["复用", "流程", "每周", "整理", "发布会", "任务分工"]):
        return NaturalLanguageRouteType.SECOND_LEVEL_ROUTE
    if any(term in compact for term in ["天气", "查一下", "查询", "weather", "forecast"]):
        return NaturalLanguageRouteType.FIRST_LEVEL_ROUTE
    return NaturalLanguageRouteType.SECOND_LEVEL_ROUTE


def _test_capability_areas(text: str) -> list[str]:
    if "复用" in text:
        return []
    areas = []
    if any(term in text for term in ["天气", "weather", "forecast"]):
        areas.append("weather_forecast")
    if any(term in text for term in ["酒店", "住宿", "吃饭", "餐厅", "景点", "门票"]):
        areas.extend(["local_life_hotel", "local_life_food", "local_life_attraction"])
    if any(term in text for term in ["行程", "路线", "流程", "每周", "整理", "发布会", "任务分工"]):
        areas.append("itinerary_route_planning")
    return list(dict.fromkeys(areas))


@pytest.fixture(autouse=True)
def _route_policy_fixture(monkeypatch):
    async def fake_default_classifier(self, payload, capability_context):
        route_type = _test_route_type(payload.user_input)
        areas = _test_capability_areas(payload.user_input)
        return NaturalLanguageClassificationDecision(
            route_type=route_type,
            confidence=0.9,
            reason="test fake LLM route policy",
            candidate_need_summary=payload.user_input[:120],
            suggested_required_inputs=["query"] if route_type != NaturalLanguageRouteType.CHAT_ONLY else [],
            required_capability_areas=areas,
            whether_existing_second_level_may_match=route_type == NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            whether_first_level_is_enough=route_type == NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
        )

    def fake_guardrail(self, text):
        route_type = _test_route_type(text)
        return route_type, "test fake guardrail for LLM policy tests"

    monkeypatch.setattr(
        NaturalLanguageRoutingService,
        "_default_llm_classifier",
        fake_default_classifier,
    )
    monkeypatch.setattr(
        NaturalLanguageRoutingService,
        "_guardrail_route",
        fake_guardrail,
    )


def make_definition(
    *,
    second_level_skill_id: str = "sls_weather",
    name: str = "Shanghai Weather Forecaster",
    user_goal: str = "复用上海天气预报能力",
    intent: str = "weather_forecast",
) -> SecondLevelSkillDefinition:
    return SecondLevelSkillDefinition(
        second_level_skill_id=second_level_skill_id,
        name=name,
        description="Reusable weather forecast capability for Shanghai.",
        user_goal=user_goal,
        intent=intent,
        first_level_skill_refs=[
            SecondLevelFirstLevelSkillRef(
                skill_id="weather_forecast",
                name="Weather Forecast",
                platform="weather",
                category="forecast",
                source_type="local_factory",
            )
        ],
        execution_policy=SecondLevelExecutionPolicy(
            mode=SecondLevelExecutionPolicyMode.SINGLE_FIRST_LEVEL_SKILL,
            expected_first_level_skill_count=1,
        ),
    )


def make_mock_definition() -> SecondLevelSkillDefinition:
    return SecondLevelSkillDefinition(
        second_level_skill_id="sls_mock_weather",
        name="Mock Weather Forecaster",
        description="Mock demo weather forecast capability.",
        user_goal="复用 mock 天气预报能力",
        intent="weather_forecast",
        first_level_skill_refs=[
            SecondLevelFirstLevelSkillRef(
                skill_id="weather_forecast_mock",
                name="Mock Weather Forecast",
                platform="weather",
                category="forecast",
                source_type="local_factory",
            )
        ],
        execution_policy=SecondLevelExecutionPolicy(
            mode=SecondLevelExecutionPolicyMode.SINGLE_FIRST_LEVEL_SKILL,
            expected_first_level_skill_count=1,
        ),
    )


def make_asset() -> PersonalSpaceSecondLevelSkillAsset:
    return PersonalSpaceSecondLevelSkillAsset(
        asset_id="psa_weather",
        user_id="user_a",
        display_name="我的上海天气能力",
        description="上海天气预报复用能力",
        tags=["weather", "上海", "forecast"],
        status=PersonalAssetStatus.ACTIVE,
        source_second_level_skill_id="sls_weather",
    )


def make_trip_definition(
    *,
    second_level_skill_id: str = "sls_shanghai_trip",
    name: str = "上海亲子旅游行程规划师",
) -> SecondLevelSkillDefinition:
    return SecondLevelSkillDefinition(
        second_level_skill_id=second_level_skill_id,
        name=name,
        description="为上海亲子两日游生成天气、酒店、餐饮和路线安排。",
        user_goal="安排上海亲子两日游",
        intent="family_trip_planning",
        first_level_skill_refs=[
            SecondLevelFirstLevelSkillRef(
                skill_id="local_life_travel",
                name="Local Life Travel Data",
                platform="local_life",
                category="travel",
                source_type="local_factory",
            ),
            SecondLevelFirstLevelSkillRef(
                skill_id="weather_forecast_open_meteo",
                name="Open-Meteo Weather Forecast",
                platform="weather",
                category="forecast",
                source_type="local_factory",
            ),
        ],
        execution_policy=SecondLevelExecutionPolicy(
            mode=SecondLevelExecutionPolicyMode.EXPLICIT_SEQUENTIAL_FIRST_LEVEL_SKILLS,
            expected_first_level_skill_count=2,
        ),
    )


def write_definition(root, definition: SecondLevelSkillDefinition) -> None:
    target = root / definition.second_level_skill_id
    target.mkdir(parents=True)
    (target / "definition.json").write_text(
        definition.model_dump_json(by_alias=True), encoding="utf-8"
    )


def make_auto_compose_result() -> SecondLevelAutoCompositionResult:
    definition = make_definition(
        second_level_skill_id="sls_auto",
        name="Weekly Public Research Summary",
        user_goal="每周整理公开资料并形成结构化摘要",
        intent="weekly_research_summary",
    )
    manifest = SkillManifest(
        skill_id="research_fetch",
        name="Research Fetch",
        platform="web",
        category="search",
        created_at="2026-04-25T00:00:00Z",
        updated_at="2026-04-25T00:00:00Z",
    )
    return SecondLevelAutoCompositionResult(
        status=SecondLevelAutoCompositionStatus.VALIDATED_NOT_SAVED,
        plan=SecondLevelCompositionPlan(
            name=definition.name,
            description=definition.description,
            user_goal=definition.user_goal,
            intent=definition.intent,
            rationale="The request is reusable and repeated.",
            first_level_needs=[{"query": "public research summary"}],
            execution_policy=definition.execution_policy,
        ),
        acquisition_results=[
            SkillAcquisitionResult(
                status=SkillAcquisitionStatus.LOCAL_HIT,
                skill_id=manifest.skill_id,
                manifest=manifest,
            )
        ],
        definition=definition,
        validation=SecondLevelSkillExecutionResult(
            second_level_skill_id=definition.second_level_skill_id,
            run_id="run_auto",
        ),
        save_decision={
            "status": "not_requested",
            "should_save": False,
            "reason": "P2-6A confirmation gate",
        },
    )


def make_auto_compose_failure() -> SecondLevelAutoCompositionFailure:
    definition = make_definition(
        second_level_skill_id="sls_auto_failed",
        name="Suzhou Family Trip Planner",
        user_goal="Plan a Suzhou family trip.",
        intent="family_trip_planning",
    )
    plan = SecondLevelCompositionPlan(
        name=definition.name,
        description=definition.description,
        user_goal=definition.user_goal,
        intent=definition.intent,
        rationale="Needs weather and lodging first-level capabilities.",
        first_level_needs=[
            {"query": "Suzhou weather forecast", "reason": "weather"},
            {"query": "Suzhou lodging recommendations", "reason": "lodging"},
        ],
        execution_policy=SecondLevelExecutionPolicy(
            mode=SecondLevelExecutionPolicyMode.EXPLICIT_SEQUENTIAL_FIRST_LEVEL_SKILLS,
            expected_first_level_skill_count=2,
        ),
    )
    return SecondLevelAutoCompositionFailure(
        stage=SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_FAILED,
        error_code="FIRST_LEVEL_ACQUISITION_FAILED",
        message="Missing lodging capability.",
        recoverable=True,
        plan=plan,
        acquisition_results=[
            SkillAcquisitionResult(
                status=SkillAcquisitionStatus.LOCAL_HIT,
                skill_id="skills/default/open-meteo-weather",
            ),
            SkillAcquisitionResult(
                status=SkillAcquisitionStatus.FAILED,
                failure="no lodging capability",
            ),
        ],
    )


@pytest.mark.asyncio
async def test_llm_classifier_success_uses_structured_decision(tmp_path):
    captured = {}

    async def fake_classifier(request, context):
        captured["context"] = context
        return NaturalLanguageClassificationDecision(
            route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            confidence=0.91,
            reason="LLM matched reusable candidate metadata.",
            candidate_need_summary="reusable weather flow",
            suggested_required_inputs=["query"],
            whether_existing_second_level_may_match=True,
            whether_first_level_is_enough=False,
        )

    definition = make_definition()
    write_definition(tmp_path, definition)
    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        list_skill_manifests=lambda **kwargs: [],
        llm_classifier=fake_classifier,
        second_level_root=tmp_path,
    )

    result = await service.route({"user_input": "帮我复用上海天气预报能力", "user_id": "user_a"})

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.classification.classifier_source == NaturalLanguageClassifierSource.LLM
    assert result.classification.confidence == 0.91
    assert captured["context"].second_level_definitions


@pytest.mark.asyncio
async def test_invalid_llm_classifier_output_falls_back_to_deterministic(tmp_path):
    async def invalid_classifier(request, context):
        return {"route_type": "not_valid", "confidence": 0.9}

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        list_skill_manifests=lambda **kwargs: [],
        llm_classifier=invalid_classifier,
        second_level_root=tmp_path,
    )

    result = await service.route({"user_input": "你好，今天怎么样？", "user_id": "user_a"})

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.route_type == NaturalLanguageRouteType.CHAT_ONLY
    assert result.classification.classifier_source == NaturalLanguageClassifierSource.FALLBACK
    assert result.classification.fallback_reason.startswith("llm_classifier_failed")


@pytest.mark.asyncio
async def test_llm_classifier_exception_falls_back_to_deterministic(tmp_path):
    async def broken_classifier(request, context):
        raise RuntimeError("model down")

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        list_skill_manifests=lambda **kwargs: [],
        llm_classifier=broken_classifier,
        second_level_root=tmp_path,
    )

    result = await service.route({"user_input": "查一下上海明天天气", "user_id": "user_a"})

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.route_type == NaturalLanguageRouteType.FIRST_LEVEL_ROUTE
    assert result.classification.classifier_source == NaturalLanguageClassifierSource.FALLBACK


@pytest.mark.asyncio
async def test_auto_compose_failure_is_preserved_as_fallback_result(tmp_path):
    async def fake_classifier(_request, _context):
        return NaturalLanguageClassificationDecision(
            route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            confidence=0.9,
            reason="Complex reusable trip planning.",
            candidate_need_summary="Suzhou family trip",
            suggested_required_inputs=["query"],
            whether_existing_second_level_may_match=False,
            whether_first_level_is_enough=False,
        )

    failure = make_auto_compose_failure()
    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        list_skill_manifests=lambda **kwargs: [],
        llm_classifier=fake_classifier,
        auto_compose_second_level_skill=lambda _request: failure,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": "我下个月想带孩子去苏州玩两天，帮我安排天气和住宿。",
            "user_id": "user_a",
        }
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.route_type == NaturalLanguageRouteType.SECOND_LEVEL_ROUTE
    assert result.status == NaturalLanguageRouteStatus.FAILED
    assert result.fallback_result is not None
    assert result.fallback_result.error_code == "FIRST_LEVEL_ACQUISITION_FAILED"
    assert result.fallback_result.plan is not None
    assert len(result.fallback_result.acquisition_results) == 2


@pytest.mark.asyncio
async def test_second_level_llm_route_corrects_to_first_level_when_capability_sufficient(tmp_path):
    manifest = SkillManifest(
        skill_id="local_life_travel",
        name="Local Life Travel Data",
        platform="meituan",
        category="food",
        created_at="2026-04-25T00:00:00Z",
        updated_at="2026-04-25T00:00:00Z",
        description="Search restaurants, attractions, leisure, and travel recommendations.",
        capabilities={
            "domains": ["local_life", "travel"],
            "resources": ["food", "restaurant", "attraction", "leisure"],
            "intents": ["search", "recommend"],
        },
    )

    async def mistaken_classifier(_request, _context):
        return NaturalLanguageClassificationDecision(
            route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            confidence=0.91,
            reason="Incorrectly treated multiple filters as composition.",
            candidate_need_summary="Family food and play near palace",
            suggested_required_inputs=["query"],
            required_capability_areas=["local_life_food", "local_life_attraction"],
            first_level_coverage={
                "covered_by_single_first_level": True,
                "candidate_identifier": "local_life_travel",
                "covered_capability_areas": ["local_life_food", "local_life_attraction"],
                "missing_capability_areas": [],
            },
            whether_existing_second_level_may_match=False,
            whether_first_level_is_enough=False,
        )

    async def fail_auto(_request):
        raise AssertionError("auto-compose should not run after first-level correction")

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        list_skill_manifests=lambda **kwargs: [manifest],
        llm_classifier=mistaken_classifier,
        auto_compose_second_level_skill=fail_auto,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": "帮我找北京故宫附近适合带孩子吃饭和玩的地方",
            "user_id": "user_a",
        }
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.route_type == NaturalLanguageRouteType.FIRST_LEVEL_ROUTE
    assert result.next_action == NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE
    assert result.classification is not None
    assert result.classification.whether_first_level_is_enough is True
    assert result.classification.fallback_reason.startswith(
        "first_level_capability_sufficiency_correction"
    )


@pytest.mark.asyncio
async def test_first_level_route_corrects_to_second_level_when_coverage_insufficient(tmp_path):
    weather_manifest = SkillManifest(
        skill_id="weather_forecast",
        name="Weather Forecast",
        platform="weather",
        category="forecast",
        created_at="2026-04-25T00:00:00Z",
        updated_at="2026-04-25T00:00:00Z",
        description="Fetch weather forecasts.",
        capabilities={
            "domains": ["weather"],
            "resources": ["forecast"],
            "intents": ["search"],
        },
    )

    async def mistaken_classifier(_request, _context):
        return NaturalLanguageClassificationDecision(
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            confidence=0.88,
            reason="Incorrectly picked simple weather.",
            candidate_need_summary="Tianjin family trip",
            suggested_required_inputs=["query"],
            required_capability_areas=[
                "local_life_hotel",
                "local_life_food",
                "local_life_attraction",
                "weather_forecast",
                "itinerary_route_planning",
            ],
            whether_existing_second_level_may_match=False,
            whether_first_level_is_enough=True,
        )

    failure = SecondLevelAutoCompositionFailure(
        stage=SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_FAILED,
        error_code="FIRST_LEVEL_ACQUISITION_FAILED",
        message="missing capabilities",
        recoverable=True,
        plan=SecondLevelCompositionPlan(
            name="Tianjin family trip",
            user_goal="Tianjin family trip",
            first_level_needs=[{"query": "weather", "reason": "weather"}],
        ),
    )

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        list_skill_manifests=lambda **kwargs: [weather_manifest],
        llm_classifier=mistaken_classifier,
        auto_compose_second_level_skill=lambda _request: failure,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": "我5月2日到5月3日想带孩子去天津玩两天，帮我安排住宿、吃饭、景点和天气注意事项。",
            "user_id": "user_a",
        }
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.route_type == NaturalLanguageRouteType.SECOND_LEVEL_ROUTE
    assert result.classification is not None
    assert result.classification.fallback_reason.startswith(
        "first_level_capability_coverage_insufficient"
    )


@pytest.mark.asyncio
async def test_first_level_sufficiency_does_not_correct_multi_step_itinerary(tmp_path):
    manifest = SkillManifest(
        skill_id="local_life_travel",
        name="Local Life Travel Data",
        platform="meituan",
        category="food",
        created_at="2026-04-25T00:00:00Z",
        updated_at="2026-04-25T00:00:00Z",
        description="Search restaurants, attractions, leisure, and travel recommendations.",
        capabilities={
            "domains": ["local_life", "travel"],
            "resources": ["food", "restaurant", "attraction", "leisure"],
            "intents": ["search", "recommend"],
        },
    )
    failure = make_auto_compose_failure()

    async def complex_classifier(_request, _context):
        return NaturalLanguageClassificationDecision(
            route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            confidence=0.91,
            reason="Itinerary needs composition.",
            candidate_need_summary="Family trip itinerary",
            suggested_required_inputs=["query"],
            whether_existing_second_level_may_match=False,
            whether_first_level_is_enough=False,
        )

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        list_skill_manifests=lambda **kwargs: [manifest],
        llm_classifier=complex_classifier,
        auto_compose_second_level_skill=lambda _request: failure,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": "我下个月想带孩子去苏州玩两天，帮我安排一个包含天气、餐饮和住宿建议的行程。",
            "user_id": "user_a",
        }
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.route_type == NaturalLanguageRouteType.SECOND_LEVEL_ROUTE
    assert result.fallback_result is failure


@pytest.mark.asyncio
async def test_llm_chat_only_conflict_with_task_signal_falls_back_even_high_confidence(tmp_path):
    async def wrong_chat_classifier(request, context):
        return NaturalLanguageClassificationDecision(
            route_type=NaturalLanguageRouteType.CHAT_ONLY,
            confidence=0.95,
            reason="incorrectly treated task as chat",
        )

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        list_skill_manifests=lambda **kwargs: [],
        llm_classifier=wrong_chat_classifier,
        second_level_root=tmp_path,
    )

    result = await service.route({"user_input": "查一下天津明天天气", "user_id": "user_a"})

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.route_type == NaturalLanguageRouteType.FIRST_LEVEL_ROUTE
    assert result.classification.classifier_source == NaturalLanguageClassifierSource.FALLBACK
    assert result.classification.fallback_reason == "llm_chat_decision_conflicted_with_guardrail_route"


@pytest.mark.asyncio
async def test_capability_context_includes_first_level_second_level_and_personal_assets(tmp_path):
    definition = make_definition()
    write_definition(tmp_path, definition)
    asset = make_asset()
    manifest = SkillManifest(
        skill_id="weather_forecast",
        name="Weather Forecast",
        platform="weather",
        category="forecast",
        created_at="2026-04-25T00:00:00Z",
        updated_at="2026-04-25T00:00:00Z",
    )
    captured = {}

    async def fake_classifier(request, context):
        captured["context"] = context
        return NaturalLanguageClassificationDecision(
            route_type=NaturalLanguageRouteType.CHAT_ONLY,
            confidence=0.95,
            reason="chat",
        )

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[asset]),
        list_skill_manifests=lambda **kwargs: [manifest],
        llm_classifier=fake_classifier,
        second_level_root=tmp_path,
    )

    await service.route(
        {
            "user_input": "你好",
            "user_id": "user_a",
            "pending_state_summary": {"state_type": "clarification"},
        }
    )

    context = captured["context"]
    assert context.first_level_skills[0].identifier == "weather_forecast"
    assert context.second_level_definitions[0].identifier == "sls_weather"
    assert context.personal_space_assets[0].identifier == "psa_weather"
    assert context.pending_state_summary["state_type"] == "clarification"


@pytest.mark.asyncio
async def test_chat_only_and_first_level_routes_do_not_search_or_compose(tmp_path):
    def fail_list(user_id):
        raise AssertionError("personal-space search should not run")

    async def fail_auto(request):
        raise AssertionError("P2-5 fallback should not run")

    service = NaturalLanguageRoutingService(
        list_personal_assets=fail_list,
        auto_compose_second_level_skill=fail_auto,
        second_level_root=tmp_path,
    )

    chat = await service.route({"user_input": "你好，今天怎么样？", "user_id": "user_a"})
    assert isinstance(chat, NaturalLanguageRouteResult)
    assert chat.route_type == NaturalLanguageRouteType.CHAT_ONLY
    assert chat.next_action == NaturalLanguageNextAction.CHAT_ONLY

    first = await service.route({"user_input": "查一下上海明天天气", "user_id": "user_a"})
    assert isinstance(first, NaturalLanguageRouteResult)
    assert first.route_type == NaturalLanguageRouteType.FIRST_LEVEL_ROUTE
    assert first.next_action == NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE


@pytest.mark.asyncio
async def test_clarification_required_for_vague_input(tmp_path):
    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        second_level_root=tmp_path,
    )

    result = await service.route({"user_input": "帮我处理一下", "user_id": "user_a"})

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.route_type == NaturalLanguageRouteType.CLARIFICATION_REQUIRED
    assert result.clarification_questions


@pytest.mark.asyncio
async def test_clarification_required_for_vague_arrangement_request(tmp_path):
    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        second_level_root=tmp_path,
    )

    result = await service.route({"user_input": "帮我安排一下", "user_id": "user_a"})

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.route_type == NaturalLanguageRouteType.CLARIFICATION_REQUIRED
    assert result.clarification_questions


@pytest.mark.asyncio
async def test_vague_arrangement_continuation_with_tourism_details_routes_second_level(tmp_path):
    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        second_level_root=tmp_path,
    )

    result_type, reason = service._classify(
        "帮我安排一下\n补充信息：我下周末想去天津玩两天，带一个孩子"
    )

    assert result_type == NaturalLanguageRouteType.SECOND_LEVEL_ROUTE
    assert "guardrail" in reason


@pytest.mark.asyncio
async def test_personal_space_hit_preferred_over_duplicate_local_definition(tmp_path):
    definition = make_definition()
    write_definition(tmp_path, definition)
    asset = make_asset()

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[asset]),
        load_second_level_skill=lambda second_level_skill_id: definition,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": "帮我复用上海天气预报能力",
            "user_id": "user_a",
            "min_candidate_score": 0.0,
        }
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.status == NaturalLanguageRouteStatus.CONFIRMATION_REQUIRED
    assert len(result.candidates) == 1
    candidate = result.candidates[0]
    assert candidate.source == SecondLevelCandidateSource.PERSONAL_SPACE_ASSET
    assert candidate.asset_id == "psa_weather"
    assert candidate.confirmation.status == "pending_confirmation"
    assert "query" in candidate.required_inputs


@pytest.mark.asyncio
async def test_local_definition_hit_when_personal_space_has_no_match(tmp_path):
    definition = make_definition(
        second_level_skill_id="sls_trip",
        name="上海周末出行决策二级 skill",
        user_goal="帮我做一个周末上海本地出行决策",
        intent="local_weekend_decision",
    )
    write_definition(tmp_path, definition)

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        second_level_root=tmp_path,
    )

    result = await service.route(
        {"user_input": "帮我复用周末上海本地出行决策流程", "user_id": "user_a"}
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.candidates[0].source == SecondLevelCandidateSource.LOCAL_SECOND_LEVEL_DEFINITION
    assert result.candidates[0].second_level_skill_id == "sls_trip"
    assert result.candidates[0].match_reasons


@pytest.mark.asyncio
async def test_candidate_presentation_includes_provider_source_risk_and_demotes_mock(tmp_path):
    real_definition = make_definition(
        second_level_skill_id="sls_real_weather",
        name="Open-Meteo Weather Forecaster",
    )
    real_definition.first_level_skill_refs[0].skill_id = "weather_forecast_open_meteo"
    real_definition.first_level_skill_refs[0].name = "Open-Meteo Weather Forecast"
    mock_definition = make_mock_definition()
    write_definition(tmp_path, real_definition)
    write_definition(tmp_path, mock_definition)

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": "帮我复用上海天气预报能力",
            "user_id": "user_a",
            "min_candidate_score": 0.0,
        }
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.candidates[0].second_level_skill_id == "sls_real_weather"
    assert result.candidates[0].presentation is not None
    assert result.candidates[0].presentation.provider == "local_factory"
    mock = next(item for item in result.candidates if item.second_level_skill_id == "sls_mock_weather")
    assert mock.presentation is not None
    assert mock.presentation.is_mock_or_demo is True
    assert mock.presentation.risks
    assert result.candidates[0].score > mock.score


@pytest.mark.asyncio
async def test_complex_need_marks_weather_only_candidate_coverage_insufficient(tmp_path):
    write_definition(tmp_path, make_definition())

    async def classifier(_request, _context):
        return NaturalLanguageClassificationDecision(
            route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            confidence=0.91,
            reason="Complex task requires multiple declared capability areas.",
            candidate_need_summary="Family trip plan",
            suggested_required_inputs=["query"],
            required_capability_areas=[
                "weather_forecast",
                "local_life_hotel",
                "local_life_food",
                "itinerary_route_planning",
            ],
            whether_existing_second_level_may_match=True,
            whether_first_level_is_enough=False,
        )

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        llm_classifier=classifier,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": (
                "我下周末想带孩子去上海玩两天，住得方便一点，想看看外滩、南京路、"
                "城隍庙和东方明珠。帮我安排完整行程，顺便考虑天气、吃饭、酒店和每天路线。"
            ),
            "user_id": "user_a",
            "min_candidate_score": 0.0,
        }
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    candidate = next(
        item for item in result.candidates if item.second_level_skill_id == "sls_weather"
    )
    coverage = candidate.capability_coverage
    assert "weather_forecast" in coverage.covered_capability_areas
    assert coverage.coverage_sufficient is False
    assert "local_life_hotel" in coverage.missing_capability_areas
    assert "local_life_food" in coverage.missing_capability_areas
    assert "itinerary_route_planning" in coverage.missing_capability_areas
    assert candidate.presentation is not None
    assert candidate.presentation.coverage_sufficient is False
    assert candidate.presentation.missing_capability_areas == coverage.missing_capability_areas


@pytest.mark.asyncio
async def test_llm_constraint_mismatch_prevents_wrong_candidate_being_sufficient(tmp_path):
    definition = make_trip_definition()
    write_definition(tmp_path, definition)
    asset = PersonalSpaceSecondLevelSkillAsset(
        asset_id="psa_shanghai_trip",
        user_id="user_a",
        display_name="上海亲子旅游行程规划师",
        description="上次保存的上海亲子两日游方案。",
        tags=["trip", "family"],
        status=PersonalAssetStatus.ACTIVE,
        source_second_level_skill_id=definition.second_level_skill_id,
        default_inputs={"destination": "上海", "trip_dates": "下周末"},
        last_successful_inputs={"destination": "上海", "travelers": "带孩子"},
    )

    async def fake_constraint_matcher(user_input, capability_summary):
        assert "杭州" in user_input
        if capability_summary.get("asset_inputs"):
            assert capability_summary["asset_inputs"]["default_inputs"]["destination"] == "上海"
        return ConstraintMatchDecision(
            is_match=False,
            confidence=0.91,
            matched_constraints=["family trip planning"],
            mismatched_constraints=["requested destination is Hangzhou, candidate saved destination is Shanghai"],
            missing_constraints=[],
            reason="The saved asset is for a different destination.",
        )

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[asset]),
        load_second_level_skill=lambda second_level_skill_id: definition,
        list_skill_manifests=lambda **kwargs: [],
        llm_constraint_matcher=fake_constraint_matcher,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": "我5月2日到5月3日想带一个孩子去杭州玩两天，帮我安排完整行程、天气、吃饭、酒店和每天路线。",
            "user_id": "user_a",
            "min_candidate_score": 0.0,
            "allow_auto_compose_fallback": False,
        }
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    assert not result.candidates


@pytest.mark.asyncio
async def test_llm_constraint_match_allows_candidate_confirmation(tmp_path):
    definition = make_trip_definition()
    write_definition(tmp_path, definition)

    async def fake_constraint_matcher(_user_input, _capability_summary):
        return ConstraintMatchDecision(
            is_match=True,
            confidence=0.88,
            matched_constraints=["same destination and task object"],
            reason="Candidate matches the requested planning task.",
        )

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        list_skill_manifests=lambda **kwargs: [],
        llm_constraint_matcher=fake_constraint_matcher,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": "我5月2日到5月3日想带一个孩子去上海玩两天，帮我安排完整行程、天气、吃饭、酒店和每天路线。",
            "user_id": "user_a",
            "min_candidate_score": 0.0,
        }
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.candidates[0].second_level_skill_id == "sls_shanghai_trip"
    assert result.candidates[0].capability_coverage.constraint_match["is_match"] is True


@pytest.mark.asyncio
async def test_local_miss_calls_p2_5_fallback_with_confirmation_safe_request(tmp_path):
    calls = []

    async def fake_auto(request):
        calls.append(request)
        return make_auto_compose_result()

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        auto_compose_second_level_skill=fake_auto,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": "帮我建立一个可复用流程，每周整理一个新领域的公开资料并形成结构化摘要",
            "user_id": "user_a",
        }
    )

    assert isinstance(result, NaturalLanguageRouteResult)
    assert calls
    assert calls[0].auto_save is False
    assert calls[0].allow_remote_search is False
    assert result.candidates[0].source == SecondLevelCandidateSource.AUTO_COMPOSED
    assert result.candidates[0].confirmation.status == "pending_confirmation"


@pytest.mark.asyncio
async def test_p2_5_failure_preserves_fallback_result_for_chat_recovery(tmp_path):
    async def fake_auto(request):
        return SecondLevelAutoCompositionFailure(
            stage=SecondLevelAutoCompositionFailureStage.LLM_UNAVAILABLE,
            error_code="LLM_UNAVAILABLE",
            message="missing llm",
            recoverable=True,
        )

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        auto_compose_second_level_skill=fake_auto,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {"user_input": "帮我建立一个可复用流程，每周整理公开资料", "user_id": "user_a"}
    )

    assert result.status == NaturalLanguageRouteStatus.FAILED
    assert isinstance(result, NaturalLanguageRouteResult)
    assert result.fallback_result is not None
    assert result.fallback_result.error_code == "LLM_UNAVAILABLE"
    assert result.fallback_result.recoverable is True


@pytest.mark.asyncio
async def test_non_tourism_complex_missing_capability_returns_structured_failure(tmp_path):
    async def fail_auto(_request):
        raise AssertionError("unsupported non-tourism task should not auto-compose mock fallback")

    service = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: PersonalAssetListResult(items=[]),
        auto_compose_second_level_skill=fail_auto,
        second_level_root=tmp_path,
    )

    result = await service.route(
        {
            "user_input": "我下周要准备一次产品发布会，帮我整理会议准备、任务分工和后续跟进。",
            "user_id": "user_a",
        }
    )

    assert result.status == NaturalLanguageRouteStatus.FAILED
    assert result.recoverable is True


@pytest.mark.asyncio
async def test_runtime_tool_delegates_to_public_api(monkeypatch):
    async def fake_route(request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.CHAT_ONLY,
            next_action=NaturalLanguageNextAction.CHAT_ONLY,
            classification_reason="chat",
        )

    monkeypatch.setattr(skill_registry, "route_natural_language_interaction", fake_route)

    result = await NaturalLanguageInteractionRouteTool().execute(
        user_input="hello",
        user_id="user_a",
    )

    assert result.success is True
    payload = json.loads(result.output)
    assert payload["route_type"] == "chat_only"


def test_main_agent_tool_collection_contains_route_tool():
    tool_names = set(Manus().available_tools.tool_map)

    assert "natural_language_interaction_route" in tool_names
    assert "skill_registry_list" in tool_names
