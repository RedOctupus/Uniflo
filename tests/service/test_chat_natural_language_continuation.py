from __future__ import annotations

import asyncio
import re
from contextlib import asynccontextmanager

import pytest

from modules.audit_trace.store import WorkflowStore
from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.api import chat_service as chat_module
from modules.orchestration.api.chat_service import ChatAgentRuntime
from modules.orchestration.run.engine import RunEngine
from modules.orchestration.skill_runtime.llm_agent_policy import set_test_policy_fake
from shared.schemas.llm_agent_policy import (
    PolicyContext,
    PolicySource,
    PolicyTask,
    ToolArgumentPolicyDecision,
)
from shared.schemas.natural_language_routing import (
    CapabilityCoverage,
    ConstraintMatchDecision,
    DialogIntentDecision,
    DialogIntentType,
    NaturalLanguageClassificationDecision,
    NaturalLanguageClassifierSource,
    NaturalLanguageNextAction,
    NaturalLanguagePendingStateType,
    NaturalLanguageRouteResult,
    NaturalLanguageRouteStatus,
    NaturalLanguageRouteType,
    SecondLevelCandidateSource,
    SecondLevelRouteCandidate,
)
from shared.schemas.personal_space import (
    PersonalAssetFailure,
    PersonalAssetFailureStage,
    PersonalAssetListResult,
    PersonalAssetResult,
    PersonalAssetStatus,
    PersonalSpaceSecondLevelSkillAsset,
)
from shared.schemas.task_triggers import (
    TaskTrigger,
    TaskTriggerListResult,
    TaskTriggerResult,
    TaskTriggerStatus,
    TaskTriggerType,
)
from shared.schemas.runtime_messages import AgentState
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
    SecondLevelFailureStage,
    SecondLevelFirstLevelSkillRef,
    SecondLevelInputContract,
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


def _test_policy_fake(context: PolicyContext):
    if context.policy_task == PolicyTask.DIALOG_INTENT:
        text = (context.user_text or "").lower()
        state = context.pending_state.get("state_type") or ""
        decision = "ask_question_or_ambiguous"
        action = ""
        if any(term in text for term in ["取消", "不要", "拒绝", "不确认", "no", "cancel", "reject", "stop"]):
            decision = "reject_or_cancel"
            action = "reject_or_cancel"
        elif state == "candidate_confirmation" and any(
            term in text for term in ["确认", "可以", "就用", "用第", "yes", "ok", "confirm"]
        ):
            decision = "confirm_candidate"
            action = "confirm_candidate"
        elif state in {
            "parameter_confirmation",
            "remote_confirmation",
            "dependency_confirmation",
            "auto_compose_remote_confirmation",
            "auto_compose_dependency_confirmation",
            "trigger_confirmation",
        } and any(term in text for term in ["确认", "可以", "安装", "执行", "开始", "没问题", "yes", "ok", "confirm"]):
            decision = "confirm_execution"
            action = "confirm_execution"
        elif state in {"input_completion", "trigger_clarification", "clarification"} and text.strip():
            decision = "provide_missing_input"
            action = "provide_missing_input"
        elif state == "post_execution_review":
            if any(term in text for term in ["不保存", "不用存", "结束", "finish", "done"]):
                decision = "end_without_save"
                action = "end_without_save"
            elif any(term in text for term in ["保存", "存", "save", "reuse"]):
                decision = "save"
                action = "save"
        if action and action not in context.allowed_actions:
            action = ""
        return {
            "decision": decision,
            "confidence": 0.9 if action else 0.4,
            "allowed_action": action,
            "reason": "test fake dialog policy",
            "missing_inputs": context.required_inputs,
            "next_mutation": action,
            "risk": context.risk_level.value,
            "source": PolicySource.TEST_FAKE.value,
            "model_provider": "test",
            "safety_blocks": [],
        }
    if context.policy_task in {PolicyTask.SKILL_INPUTS, PolicyTask.TOOL_ARGUMENTS, PolicyTask.RESOLVER}:
        text = " ".join(
            item
            for item in [context.original_user_input, context.user_text]
            if item
        )
        values = dict(context.known_inputs or {})
        wanted_fields = set(context.required_inputs) | set((context.tool_context or {}).get("allowed_fields") or [])
        if "recovery_option" in wanted_fields:
            lower = text.lower()
            option = ""
            if any(term in lower for term in ["等待", "wait"]):
                option = "wait"
            elif any(term in lower for term in ["重试", "再试", "retry"]):
                option = "retry"
            elif any(term in lower for term in ["远程", "搜索", "remote"]):
                option = "remote_search"
            elif any(term in lower for term in ["降级", "基础", "degrade"]):
                option = "degrade_continue"
            elif any(term in lower for term in ["换", "switch"]):
                option = "switch_capability"
            elif any(term in lower for term in ["取消", "cancel"]):
                option = "cancel"
            values = {"recovery_option": option} if option else {}
        else:
            date_match = re.search(
                r"((?:20\d{2}年)?\d{1,2}月\d{1,2}日)\s*(?:到|至|—|-|~)\s*((?:20\d{2}年)?\d{1,2}月\d{1,2}日)",
                text,
            )
            if date_match:
                values.setdefault("dates", f"{date_match.group(1)}到{date_match.group(2)}")
                values.setdefault("date_range", f"{date_match.group(1)}到{date_match.group(2)}")
            elif "下周末" in text:
                values.setdefault("trip_dates_info", "下周末")
                values.setdefault("trip_dates", "下周末")
                values.setdefault("date_range", "下周末")
            elif "周末" in text:
                values.setdefault("trip_dates", "周末")
                values.setdefault("date_range", "周末")
            for city in ["上海", "北京", "广州", "深圳", "杭州", "成都", "南京", "苏州", "天津"]:
                if city in text:
                    values.setdefault("destination", city)
                    values.setdefault("destination_info", city)
                    values.setdefault("location", city)
                    values.setdefault("city", city)
                    break
            travelers = re.search(r"(一个孩子|带孩子|一家三口|一大一小|\d+\s*个?孩子)", text)
            if travelers:
                values.setdefault("travelers", travelers.group(1))
                values.setdefault("travelers_info", travelers.group(1))
            if "query" in wanted_fields:
                query = context.original_user_input or context.user_text
                previous = None
                while previous != query:
                    previous = query
                    query = re.sub(r"^(帮我|请|麻烦|查一下|查|查询|看看|看一下)+", "", query)
                query = re.sub(r"(，|,|。)?并且以后.*$", "", query)
                query = re.sub(r"(，|,|。)?以后.*$", "", query)
                if context.policy_task == PolicyTask.SKILL_INPUTS:
                    values["query"] = query.strip(" ，,。.!！?？")
                else:
                    values.setdefault("query", query.strip(" ，,。.!！?？"))
            if context.policy_task == PolicyTask.RESOLVER:
                location = values.get("location") or values.get("city") or values.get("destination") or ""
                values = {"location": location} if location else {}
        allowed = set(context.required_inputs) | set((context.tool_context or {}).get("allowed_fields") or [])
        if allowed:
            values = {key: value for key, value in values.items() if key in allowed}
        return {
            "normalized_inputs": values,
            "provider_config": {},
            "resolver_evidence": [],
            "field_sources": [
                {"field": key, "value_summary": str(value), "source_type": "test_fake", "confidence": 0.8}
                for key, value in values.items()
            ],
            "missing_inputs": [key for key in context.required_inputs if not values.get(key)],
            "schema_errors": [],
            "confidence": 0.9 if values else 0.3,
            "reason": "test fake tool policy",
            "fallback_reason": "",
            "safety_blocks": [],
            "source": PolicySource.TEST_FAKE.value,
            "model_provider": "test",
        }
    return None


@pytest.fixture(autouse=True)
def _policy_fake_fixture():
    set_test_policy_fake(_test_policy_fake)
    yield
    set_test_policy_fake(None)


class _Memory:
    def clear(self) -> None:
        return None

    def add_message(self, _message) -> None:
        return None


class _ChatOnlyAgent:
    name = "chat-only-agent"
    max_steps = 1

    def __init__(self) -> None:
        self.state = AgentState.IDLE
        self.current_step = 0
        self.memory = _Memory()
        self.final_answer = "普通聊天回答"
        self.current_thought = ""
        self.last_tool_result = None
        self.tool_calls = []

    def update_memory(self, _role: str, _content: str) -> None:
        return None

    @asynccontextmanager
    async def state_context(self, state: AgentState):
        self.state = state
        yield

    async def think(self) -> bool:
        self.final_answer = "普通聊天回答"
        self.state = AgentState.FINISHED
        return False

    def is_stuck(self) -> bool:
        return False

    def handle_stuck_state(self) -> None:
        return None

    async def cleanup(self) -> None:
        return None


def _runtime(tmp_path) -> ChatAgentRuntime:
    return ChatAgentRuntime(
        run_engine=RunEngine(RunStore(tmp_path / "runs.db")),
        store=WorkflowStore(tmp_path / "chat.db"),
        agent_factory=lambda: asyncio.sleep(0, result=_ChatOnlyAgent()),
    )


async def _fake_first_level_execution(
    self, *, prompt, run_id, acquisition_payload, policy_evidence
):
    return True, "一级能力执行完成", {
        "status": "completed",
        "skill_id": acquisition_payload.get("skill_id", ""),
        "inputs": {"query": prompt},
        "policy_evidence": policy_evidence
        or {
            "policy_source": "deterministic_guardrail",
            "confidence": 1.0,
            "normalized_inputs": {"query": prompt},
            "safety_blocks": [],
        },
        "rendered_execution": {"user_facing_answer": "一级能力执行完成"},
        "provider_failure": {},
    }


def _candidate_route(required_inputs=None) -> NaturalLanguageRouteResult:
    candidate = SecondLevelRouteCandidate(
        candidate_id="sls_weather",
        source=SecondLevelCandidateSource.LOCAL_SECOND_LEVEL_DEFINITION,
        score=0.9,
        why_suitable="适合复用天气判断能力。",
        required_inputs=required_inputs or ["query"],
        capability_summary={"name": "天气判断"},
        second_level_skill_id="sls_weather",
    )
    return NaturalLanguageRouteResult(
        status=NaturalLanguageRouteStatus.CONFIRMATION_REQUIRED,
        route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
        next_action=NaturalLanguageNextAction.CONFIRM_SECOND_LEVEL_CANDIDATE,
        classification_reason="second-level",
        candidates=[candidate],
    )


def _weather_only_trip_candidate_route() -> NaturalLanguageRouteResult:
    candidate = SecondLevelRouteCandidate(
        candidate_id="sls_weather",
        source=SecondLevelCandidateSource.LOCAL_SECOND_LEVEL_DEFINITION,
        score=0.62,
        why_suitable="只覆盖上海天气判断。",
        required_inputs=["query"],
        capability_summary={"name": "天气判断", "domains": ["weather"]},
        capability_coverage=CapabilityCoverage(
            required_capability_areas=[
                "local_life_travel_data",
                "weather_forecast",
                "itinerary_route_planning",
            ],
            covered_capability_areas=["weather_forecast"],
            missing_capability_areas=[
                "local_life_travel_data",
                "itinerary_route_planning",
            ],
            coverage_sufficient=False,
            coverage_reason="Candidate only covers weather.",
        ),
        second_level_skill_id="sls_weather",
    )
    return NaturalLanguageRouteResult(
        status=NaturalLanguageRouteStatus.CONFIRMATION_REQUIRED,
        route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
        next_action=NaturalLanguageNextAction.CONFIRM_SECOND_LEVEL_CANDIDATE,
        classification_reason="second-level",
        candidates=[candidate],
    )


def _definition(second_level_skill_id: str = "sls_adjusted") -> SecondLevelSkillDefinition:
    return SecondLevelSkillDefinition(
        second_level_skill_id=second_level_skill_id,
        name="调整后的天气能力",
        description="根据用户反馈调整后的天气处理能力。",
        user_goal="按用户调整要求处理天气信息",
        intent="weather_adjusted",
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


def _auto_compose_result(second_level_skill_id: str = "sls_adjusted") -> SecondLevelAutoCompositionResult:
    definition = _definition(second_level_skill_id)
    return SecondLevelAutoCompositionResult(
        status=SecondLevelAutoCompositionStatus.VALIDATED_NOT_SAVED,
        plan=SecondLevelCompositionPlan(
            name=definition.name,
            description=definition.description,
            user_goal=definition.user_goal,
            intent=definition.intent,
            rationale="用户要求调整执行方式。",
            first_level_needs=[{"query": "weather adjustment"}],
            execution_policy=definition.execution_policy,
        ),
        acquisition_results=[
            SkillAcquisitionResult(
                status=SkillAcquisitionStatus.LOCAL_HIT,
                skill_id="weather_forecast",
                manifest=SkillManifest(
                    skill_id="weather_forecast",
                    name="Weather Forecast",
                    platform="weather",
                    category="forecast",
                    created_at="2026-04-25T00:00:00Z",
                    updated_at="2026-04-25T00:00:00Z",
                ),
            )
        ],
        definition=definition,
        validation=SecondLevelSkillExecutionResult(
            second_level_skill_id=definition.second_level_skill_id,
            run_id="run_adjusted_validation",
        ),
        save_decision={
            "status": "not_requested",
            "should_save": False,
            "reason": "adjustment candidate",
        },
    )


def _asset(
    asset_id: str = "psa_saved",
    *,
    default_inputs: dict | None = None,
    last_successful_inputs: dict | None = None,
) -> PersonalSpaceSecondLevelSkillAsset:
    return PersonalSpaceSecondLevelSkillAsset(
        asset_id=asset_id,
        user_id="default_user",
        display_name="天气判断",
        description="适合复用天气判断能力。",
        tags=["local_second_level_definition"],
        status=PersonalAssetStatus.ACTIVE,
        source_second_level_skill_id="sls_weather",
        default_inputs=default_inputs or {},
        last_successful_inputs=last_successful_inputs or {},
    )


def _collect_stream_events(response):
    async def collect():
        events = []
        async for chunk in response.body_iterator:
            text = chunk.decode() if isinstance(chunk, bytes) else chunk
            for block in text.split("\n\n"):
                if block.startswith("data: "):
                    import json

                    events.append(json.loads(block[6:]))
        return events

    return asyncio.run(collect())


def test_chat_only_still_uses_agent_path(tmp_path, monkeypatch):
    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.CHAT_ONLY,
            next_action=NaturalLanguageNextAction.CHAT_ONLY,
            classification_reason="chat",
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    runtime = _runtime(tmp_path)

    result = asyncio.run(runtime.run("你好"))

    assert result["content"] == "普通聊天回答"
    assert result["metadata"]["agent"] == "chat-only-agent"
    assert result["metadata"]["policy_evidence"]["policy_source"] == "deterministic_guardrail"
    assert result["metadata"]["policy_evidence"]["next_action"] == "chat"


def test_second_level_candidate_confirmation_missing_input_and_execution(tmp_path, monkeypatch):
    calls = []

    async def fake_route(_request):
        return _candidate_route(required_inputs=["destination"])

    async def fake_execute(request):
        calls.append(request)
        return SecondLevelSkillExecutionResult(
            second_level_skill_id=request["second_level_skill_id"],
            run_id="run_exec",
            output_summary={"ok": True},
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "execute_second_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我安排周末出行"))
    assert first["status"] == "waiting_input"
    assert first["requires_input"] is True

    second = asyncio.run(runtime.run("确认", session_id=first["session_id"]))
    assert second["status"] == "waiting_input"
    assert "destination" in second["metadata"]["missing_inputs"]

    third = asyncio.run(runtime.run("destination: 上海", session_id=first["session_id"]))
    assert third["metadata"]["pending_state"] == "parameter_confirmation"

    final = asyncio.run(runtime.run("确认执行", session_id=first["session_id"]))
    assert final["status"] == "waiting_input"
    assert final["requires_input"] is True
    assert final["metadata"]["pending_state"] == "post_execution_review"
    assert calls[0]["second_level_skill_id"] == "sls_weather"
    assert calls[0]["inputs"]["destination"] == "上海"
    pending = runtime._pending_state(first["session_id"])
    assert pending["state_type"] == NaturalLanguagePendingStateType.POST_EXECUTION_REVIEW.value
    assert pending["metadata"]["second_level_skill_id"] == "sls_weather"


def test_candidate_insufficiency_rejection_continues_to_auto_compose(tmp_path, monkeypatch):
    auto_calls = []

    async def fake_route(_request):
        return _weather_only_trip_candidate_route()

    async def fake_auto_compose(request):
        auto_calls.append(request)
        return _auto_compose_result("sls_trip_auto")

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "auto_compose_second_level_skill", fake_auto_compose)
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)
    runtime._dialog_intent_classifier = lambda _text, _pending: DialogIntentDecision(
        intent=DialogIntentType.ADJUSTMENT_REQUEST,
        confidence=0.92,
        reason="User says existing candidate is insufficient and asks to create a complete plan.",
        source=NaturalLanguageClassifierSource.LLM,
        safe_to_advance=True,
    )

    first = asyncio.run(
        runtime.run(
            "我下周末想带孩子去上海玩两天，顺便考虑天气、吃饭、酒店和每天路线。"
        )
    )
    second = asyncio.run(
        runtime.run("这个不满足，只包含天气，继续创建完整方案", session_id=first["session_id"])
    )

    assert second["status"] == "waiting_input"
    assert second["metadata"]["pending_state"] == "candidate_confirmation"
    assert auto_calls
    assert auto_calls[0]["max_first_level_skills"] >= 2
    assert auto_calls[0]["allow_remote_search"] is True
    assert runtime._pending_state(first["session_id"])["state_type"] == "candidate_confirmation"


def test_candidate_mismatch_feedback_continues_to_auto_compose(tmp_path, monkeypatch):
    auto_calls = []
    candidate = SecondLevelRouteCandidate(
        candidate_id="psa_shanghai_trip",
        source=SecondLevelCandidateSource.PERSONAL_SPACE_ASSET,
        score=0.55,
        why_suitable="旧的上海亲子行程。",
        required_inputs=["query", "dates", "travelers", "destination"],
        capability_summary={"name": "上海亲子旅游行程规划师"},
        capability_coverage=CapabilityCoverage(
            required_capability_areas=["local_life_travel_data", "itinerary_route_planning"],
            covered_capability_areas=["local_life_travel_data", "itinerary_route_planning"],
            missing_capability_areas=["constraint_match"],
            coverage_sufficient=False,
            coverage_reason="LLM found constraint mismatch.",
            constraint_match={
                "is_match": False,
                "confidence": 0.9,
                "mismatched_constraints": ["requested Hangzhou, candidate Shanghai"],
                "reason": "Different destination.",
            },
        ),
        second_level_skill_id="sls_shanghai_trip",
    )

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.CONFIRMATION_REQUIRED,
            route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.CONFIRM_SECOND_LEVEL_CANDIDATE,
            candidates=[candidate],
        )

    async def fake_auto_compose(request):
        auto_calls.append(request)
        return _auto_compose_result("sls_hangzhou_auto")

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "auto_compose_second_level_skill", fake_auto_compose)
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)
    runtime._dialog_intent_classifier = lambda _text, _pending: DialogIntentDecision(
        intent=DialogIntentType.ADJUSTMENT_REQUEST,
        confidence=0.93,
        reason="User says the candidate is for the wrong target and requests a replacement.",
        source=NaturalLanguageClassifierSource.LLM,
        safe_to_advance=True,
    )

    first = asyncio.run(runtime.run("我5月2日到5月3日想带一个孩子去杭州玩两天，帮我安排完整行程。"))
    second = asyncio.run(
        runtime.run("这个不对，我要的是杭州，不是上海。继续帮我安排杭州。", session_id=first["session_id"])
    )

    assert second["metadata"]["pending_state"] == "candidate_confirmation"
    assert auto_calls
    assert "杭州" in auto_calls[0]["user_need"]


def test_natural_parameter_extraction_supports_travel_aliases(tmp_path):
    runtime = _runtime(tmp_path)
    pending = {
        "original_user_input": "我5月2日到5月3日想带一个孩子去杭州玩两天，帮我安排完整行程。",
        "candidate": {},
    }

    extraction = asyncio.run(
        runtime._extract_parameters(
            pending=pending,
            current_reply="用第一个",
            required=["dates", "travelers", "destination"],
        )
    )

    assert extraction.values["dates"] == "5月2日到5月3日"
    assert extraction.values["travelers"] == "一个孩子"
    assert extraction.values["destination"] == "杭州"


def test_parameter_extraction_maps_natural_travelers_to_info_key(tmp_path):
    runtime = _runtime(tmp_path)
    pending = {
        "original_user_input": "我下周末想去天津玩两天，带一个孩子，帮我安排一下吃住玩和天气注意事项。",
        "candidate": {"required_inputs": ["query", "travelers_info", "destination_info", "trip_dates_info"]},
    }

    extraction = asyncio.run(
        runtime._extract_parameters(
            pending=pending,
            current_reply="可以，按这个方案继续",
            required=["query", "travelers_info", "destination_info", "trip_dates_info"],
        )
    )

    assert extraction.values["travelers_info"] == "一个孩子"
    assert extraction.values["destination_info"] == "天津"
    assert extraction.values["trip_dates_info"] == "下周末"
    assert "可以，按这个方案继续" not in extraction.values["query"]


def test_auto_compose_input_mismatch_enters_input_completion(tmp_path, monkeypatch):
    definition = _definition("sls_trip_auto")
    definition.input_contract = SecondLevelInputContract(
        required=["dates", "travelers", "destination"],
        schema_summary={},
    )
    failure = SecondLevelAutoCompositionFailure(
        stage=SecondLevelAutoCompositionFailureStage.EXECUTION_VALIDATION_FAILED,
        error_code="SECOND_LEVEL_INPUT_MISMATCH",
        message="missing inputs",
        recoverable=True,
        definition=definition,
        validation=SecondLevelSkillFailure(
            stage=SecondLevelFailureStage.INPUT_VALIDATION_FAILED,
            error_code="SECOND_LEVEL_INPUT_MISMATCH",
            message="missing travelers",
            details={"missing_inputs": ["travelers"]},
            recoverable=True,
        ),
    )

    async def fake_route(_request):
        return _weather_only_trip_candidate_route()

    async def fake_auto_compose(_request):
        return failure

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "auto_compose_second_level_skill", fake_auto_compose)
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)
    runtime._dialog_intent_classifier = lambda _text, _pending: DialogIntentDecision(
        intent=DialogIntentType.ADJUSTMENT_REQUEST,
        confidence=0.9,
        reason="User asks to create a fuller candidate.",
        source=NaturalLanguageClassifierSource.LLM,
        safe_to_advance=True,
    )

    first = asyncio.run(runtime.run("我5月2日到5月3日想去杭州玩两天，考虑天气、吃饭、酒店和路线。"))
    second = asyncio.run(runtime.run("这个只包含天气，继续创建完整方案", session_id=first["session_id"]))

    assert second["metadata"]["pending_state"] == "input_completion"
    assert "travelers" in second["metadata"]["missing_inputs"]
    assert "dates" not in second["metadata"]["missing_inputs"]
    assert "destination" not in second["metadata"]["missing_inputs"]


def test_auto_compose_missing_first_level_capability_is_recoverable(tmp_path):
    successful = _auto_compose_result("sls_trip_auto")
    plan = SecondLevelCompositionPlan(
        name=successful.plan.name,
        description=successful.plan.description,
        user_goal=successful.plan.user_goal,
        intent=successful.plan.intent,
        rationale=successful.plan.rationale,
        first_level_needs=[
            {"query": "weather forecast", "reason": "weather"},
            {"query": "hotel recommendations", "reason": "lodging"},
        ],
        execution_policy=SecondLevelExecutionPolicy(
            mode=SecondLevelExecutionPolicyMode.EXPLICIT_SEQUENTIAL_FIRST_LEVEL_SKILLS,
            expected_first_level_skill_count=2,
        ),
    )
    weather_hit = SkillAcquisitionResult(
        status=SkillAcquisitionStatus.LOCAL_HIT,
        skill_id="weather_forecast",
    )
    failure = SecondLevelAutoCompositionFailure(
        stage=SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_FAILED,
        error_code="FIRST_LEVEL_ACQUISITION_FAILED",
        message="missing lodging capability",
        recoverable=True,
        plan=plan,
        acquisition_results=[
            weather_hit,
            SkillAcquisitionResult(
                status=SkillAcquisitionStatus.FAILED,
                failure="no hotel capability",
            ),
        ],
    )
    runtime = _runtime(tmp_path)

    result = asyncio.run(
        runtime._handle_auto_compose_chat_result(
            "session-capability-gap",
            "run-capability-gap",
            failure,
            original_user_input="安排一个包含天气和住宿的旅行方案",
            fallback_reason="test_missing_first_level",
        )
    )

    gap = result["metadata"]["recoverable_capability_gap"]
    assert result["status"] == "waiting_input"
    assert result["metadata"]["pending_state"] == "auto_compose_capability_choice"
    assert gap["required_capability_areas"]
    assert gap["covered_capability_areas"] == ["weather"]
    assert gap["missing_capability_areas"] == ["lodging"]
    assert gap["can_continue_remote_search"] is True
    assert set(gap["choices"]) == {"continue_remote_search", "continue_degraded", "cancel"}
    assert result["metadata"]["policy_evidence"]["policy_source"] == "deterministic_guardrail"
    assert result["metadata"]["policy_evidence"]["safety_blocks"][0]["code"] == (
        "missing_first_level_capability"
    )
    assert runtime._pending_state("session-capability-gap")["state_type"] == (
        NaturalLanguagePendingStateType.AUTO_COMPOSE_CAPABILITY_CHOICE.value
    )


def test_route_fallback_failure_enters_auto_compose_capability_choice(tmp_path, monkeypatch):
    plan = SecondLevelCompositionPlan(
        name="Suzhou Family Trip Planner",
        description="Plan a Suzhou family trip.",
        user_goal="Plan Suzhou family trip with weather and lodging.",
        intent="family_trip_planning",
        rationale="Needs multiple first-level capabilities.",
        first_level_needs=[
            {"query": "Suzhou weather forecast", "reason": "weather"},
            {"query": "Suzhou lodging recommendations", "reason": "lodging"},
        ],
        execution_policy=SecondLevelExecutionPolicy(
            mode=SecondLevelExecutionPolicyMode.EXPLICIT_SEQUENTIAL_FIRST_LEVEL_SKILLS,
            expected_first_level_skill_count=2,
        ),
    )
    failure = SecondLevelAutoCompositionFailure(
        stage=SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_FAILED,
        error_code="FIRST_LEVEL_ACQUISITION_FAILED",
        message="missing lodging capability",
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

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.FAILED,
            route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FAILED,
            classification_reason="auto-compose fallback failed",
            fallback_result=failure,
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    runtime = _runtime(tmp_path)

    result = asyncio.run(
        runtime.run("我下个月想带孩子去苏州玩两天，帮我安排天气和住宿。")
    )

    gap = result["metadata"]["recoverable_capability_gap"]
    assert result["status"] == "waiting_input"
    assert result["metadata"]["pending_state"] == "auto_compose_capability_choice"
    assert gap["covered_capability_areas"] == ["weather"]
    assert gap["missing_capability_areas"] == ["lodging"]
    assert result["metadata"]["policy_evidence"]["safety_blocks"][0]["code"] == (
        "missing_first_level_capability"
    )


def test_chat_auto_compose_remote_confirmation_resumes_after_user_confirm(tmp_path, monkeypatch):
    auto_calls = []
    successful = _auto_compose_result("sls_trip_auto")
    pending_remote = SecondLevelAutoCompositionFailure(
        stage=SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_PENDING,
        error_code="FIRST_LEVEL_ACQUISITION_PENDING",
        message="remote confirmation required",
        recoverable=True,
        details={
            "continuation": {
                "plan": successful.plan.model_dump(mode="json"),
                "acquisition_results": [],
                "current_need_index": 0,
                "pending_acquisition_request": {
                    "query": "Shanghai weather",
                    "allow_remote_search": True,
                    "remote_sources": ["skillhub"],
                },
                "pending_acquisition_status": SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED.value,
                "pending_acquisition_result": SkillAcquisitionResult(
                    status=SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED,
                    source_type=SkillSourceType.SKILLHUB,
                    source_ref="remote/weather",
                    pending_remote_candidate=PendingRemoteCandidate(
                        source_type=SkillSourceType.SKILLHUB,
                        source_ref="remote/weather",
                        name="Remote Weather",
                    ),
                ).model_dump(mode="json"),
            }
        },
    )

    async def fake_route(_request):
        return _weather_only_trip_candidate_route()

    async def fake_auto_compose(request):
        auto_calls.append(request)
        if len(auto_calls) == 1:
            return pending_remote
        return successful

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "auto_compose_second_level_skill", fake_auto_compose)
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)
    runtime._dialog_intent_classifier = lambda _text, _pending: DialogIntentDecision(
        intent=DialogIntentType.ADJUSTMENT_REQUEST
        if (_pending.get("state_type") == NaturalLanguagePendingStateType.CANDIDATE_CONFIRMATION.value)
        else DialogIntentType.CONFIRM_EXECUTION,
        confidence=0.9,
        reason="Test policy advances the pending state.",
        source=NaturalLanguageClassifierSource.LLM,
        safe_to_advance=True,
    )

    first = asyncio.run(runtime.run("上海亲子旅行，考虑天气、吃饭、酒店和路线。"))
    pending = asyncio.run(
        runtime.run("这个只包含天气，继续创建完整方案", session_id=first["session_id"])
    )
    resumed = asyncio.run(runtime.run("确认安装", session_id=first["session_id"]))

    assert pending["metadata"]["pending_state"] == "auto_compose_remote_confirmation"
    assert resumed["status"] == "waiting_input"
    assert resumed["metadata"]["pending_state"] == "candidate_confirmation"
    assert auto_calls[1]["continuation"]["pending_acquisition_request"]["remote_confirmation"] == "confirm"
    assert auto_calls[1]["continuation"]["pending_acquisition_request"]["confirmed_source_ref"] == "remote/weather"


def test_p2_5_fallback_candidate_uses_same_confirmation_loop(tmp_path, monkeypatch):
    async def fake_route(_request):
        route = _candidate_route()
        route.candidates[0].source = SecondLevelCandidateSource.AUTO_COMPOSED
        return route

    async def fake_execute(request):
        return SecondLevelSkillExecutionResult(
            second_level_skill_id=request["second_level_skill_id"],
            run_id="run_exec",
            output_summary={"query": request["inputs"]["query"]},
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "execute_second_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我建立一个每周整理资料的流程"))
    second = asyncio.run(runtime.run("就用这个", session_id=first["session_id"]))
    final = asyncio.run(runtime.run("确认", session_id=first["session_id"]))

    assert second["metadata"]["pending_state"] == "parameter_confirmation"
    assert final["metadata"]["pending_state"] == "post_execution_review"
    assert final["metadata"]["execution"]["second_level_skill_id"] == "sls_weather"


def test_natural_language_query_extraction_ignores_candidate_confirmation(tmp_path, monkeypatch):
    async def fake_route(_request):
        return _candidate_route(required_inputs=["query"])

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我查上海明天天气，并且以后可以复用这个能力"))
    second = asyncio.run(runtime.run("用第一个", session_id=first["session_id"]))

    assert second["metadata"]["pending_state"] == "parameter_confirmation"
    assert second["metadata"]["inputs"]["query"] == "上海明天天气"
    assert "用第一个" not in second["metadata"]["inputs"]["query"]
    assert second["metadata"]["dialog_intent"]["intent"] == "confirm_candidate"
    assert second["metadata"]["parameter_extraction"]["ignored_reply_as_dialog_intent"] is True


def test_confirm_execution_text_does_not_enter_query(tmp_path, monkeypatch):
    calls = []

    async def fake_route(_request):
        return _candidate_route(required_inputs=["query"])

    async def fake_execute(request):
        calls.append(request)
        return SecondLevelSkillExecutionResult(
            second_level_skill_id=request["second_level_skill_id"],
            run_id="run_exec",
            output_summary={"ok": True},
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "execute_second_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我查上海明天天气，并且以后可以复用这个能力"))
    asyncio.run(runtime.run("用第一个", session_id=first["session_id"]))
    final = asyncio.run(runtime.run("确认执行", session_id=first["session_id"]))

    assert final["metadata"]["dialog_intent"]["intent"] == "confirm_execution"
    assert calls[0]["inputs"]["query"] == "上海明天天气"
    assert "确认执行" not in calls[0]["inputs"]["query"]
    assert final["metadata"]["rendered_execution"]["user_facing_answer"]


def test_dialog_intent_classifier_by_pending_state(tmp_path):
    runtime = _runtime(tmp_path)

    cases = [
        ("candidate_confirmation", "就用你推荐的那个吧", DialogIntentType.CONFIRM_CANDIDATE),
        ("parameter_confirmation", "没问题，开始吧", DialogIntentType.CONFIRM_EXECUTION),
        ("post_execution_review", "这个不错，帮我存下来", DialogIntentType.SAVE),
        ("post_execution_review", "不用存了，这次看看就行", DialogIntentType.END_WITHOUT_SAVE),
        ("post_execution_review", "结果不太对，我想让它同时考虑穿衣建议", DialogIntentType.ASK_QUESTION_OR_AMBIGUOUS),
        ("remote_confirmation", "这是什么风险", DialogIntentType.ASK_QUESTION_OR_AMBIGUOUS),
    ]

    for state_type, reply, expected in cases:
        decision = asyncio.run(runtime._classify_dialog_intent(reply, {"state_type": state_type}))
        assert decision.intent == expected
    assert (
        asyncio.run(runtime._classify_dialog_intent("这是什么风险", {"state_type": "remote_confirmation"})).safe_to_advance
        is False
    )


def test_dialog_intent_classifier_invalid_output_falls_back(tmp_path):
    runtime = _runtime(tmp_path)
    runtime._dialog_intent_classifier = lambda _text, _pending: {"intent": "not-valid", "confidence": 0.9}

    decision = asyncio.run(
        runtime._classify_dialog_intent(
            "就用你推荐的那个吧", {"state_type": "candidate_confirmation"}
        )
    )

    assert decision.intent == DialogIntentType.CONFIRM_CANDIDATE
    assert decision.source.value == "fallback"
    assert decision.policy_evidence["fallback_reason"].startswith("dialog_intent_classifier_failed")


def test_llm_agent_policy_disallowed_action_does_not_advance(tmp_path):
    runtime = _runtime(tmp_path)

    def fake_policy(_context):
        return {
            "decision": "confirm_execution",
            "confidence": 0.99,
            "allowed_action": "confirm_execution",
            "reason": "bad proposal for candidate state",
            "next_mutation": "execute_second_level_skill",
            "risk": "high",
        }

    set_test_policy_fake(fake_policy)
    try:
        decision = asyncio.run(
            runtime._classify_dialog_intent(
                "sure, do it",
                {"state_type": "candidate_confirmation"},
            )
        )
    finally:
        set_test_policy_fake(None)

    assert decision.safe_to_advance is False
    assert decision.intent == DialogIntentType.ASK_QUESTION_OR_AMBIGUOUS
    assert decision.policy_evidence["fallback_reason"] == "dialog_policy_blocked"
    assert decision.policy_evidence["safety_blocks"][0]["code"] == "disallowed_action"


def test_llm_agent_policy_natural_save_decision_carries_evidence(tmp_path):
    runtime = _runtime(tmp_path)

    def fake_policy(_context):
        return {
            "decision": "save",
            "confidence": 0.91,
            "allowed_action": "save",
            "reason": "user asks to keep it for later",
            "next_mutation": "save_second_level_skill_asset",
            "risk": "medium",
            "source": "llm_agent",
            "model_provider": "test-llm",
        }

    set_test_policy_fake(fake_policy)
    try:
        decision = asyncio.run(
            runtime._classify_dialog_intent(
                "this worked, keep it around for later",
                {"state_type": "post_execution_review"},
            )
        )
    finally:
        set_test_policy_fake(None)

    assert decision.intent == DialogIntentType.SAVE
    assert decision.safe_to_advance is True
    assert decision.source.value == "llm"
    assert decision.policy_evidence["policy_source"] == "llm_agent"
    assert decision.policy_evidence["model_provider"] == "test-llm"


def test_llm_agent_policy_maps_mixed_language_inputs_without_query_prefix(tmp_path):
    runtime = _runtime(tmp_path)

    def fake_policy(_context):
        return {
            "normalized_inputs": {
                "query": "Shanghai weather tomorrow for two adults and one child",
                "destination": "Shanghai",
                "date_range": "tomorrow",
                "travelers": "two adults and one child",
            },
            "field_sources": [
                {
                    "field": "destination",
                    "value_summary": "Shanghai",
                    "source_type": "user_text",
                    "source_text_excerpt": "上海 Shanghai tomorrow",
                    "confidence": 0.9,
                }
            ],
            "missing_inputs": [],
            "schema_errors": [],
            "confidence": 0.9,
            "reason": "mapped mixed language inputs",
            "source": "llm_agent",
            "model_provider": "test-llm",
        }

    set_test_policy_fake(fake_policy)
    try:
        decision = asyncio.run(
            runtime._extract_parameters(
                pending={"original_user_input": "上海 Shanghai tomorrow 两个大人一个孩子"},
                current_reply="",
                required=["query", "destination", "date_range", "travelers"],
            )
        )
    finally:
        set_test_policy_fake(None)

    assert decision.values["destination"] == "Shanghai"
    assert decision.values["date_range"] == "tomorrow"
    assert decision.values["travelers"] == "two adults and one child"
    assert decision.policy_evidence["policy_source"] == "llm_agent"


def test_weather_execution_renderer_returns_user_readable_summary(tmp_path, monkeypatch):
    async def fake_route(_request):
        return _candidate_route(required_inputs=["query"])

    data_result = {
        "batch_id": "batch_1",
        "query": "上海明天天气",
        "platform": "weather",
        "category": "forecast",
        "fetched_at": "2026-04-25T00:00:00Z",
        "ttl_seconds": 1800,
        "is_cached": False,
        "total": 1,
        "records": [
            {
                "id": "weather_shanghai_2026-04-26",
                "source_url": "https://open-meteo.com/en/docs",
                "title": "上海 2026-04-26 天气预报",
                "location": "上海, China",
                "tags": ["weather", "forecast"],
                "extra": {
                    "date": "2026-04-26",
                    "temperature_max": 25,
                    "temperature_min": 17,
                    "precipitation_probability_max": 20,
                    "wind_speed_10m_max": 12,
                    "provider": "open-meteo",
                },
            }
        ],
        "errors": [],
    }

    async def fake_execute(request):
        return SecondLevelSkillExecutionResult(
            second_level_skill_id=request["second_level_skill_id"],
            run_id="run_exec",
            output_summary={
                "success": True,
                "summary": "Finished 1 first-level skill execution(s), success=True",
                "first_level_results": [
                    {
                        "result_path": "/tmp/weather.json",
                        "steps": [{"output": __import__("json").dumps(data_result, ensure_ascii=False)}],
                    }
                ],
            },
            skill_execution_report_path="/tmp/weather.json",
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "execute_second_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我查上海明天天气，并且以后可以复用这个能力"))
    asyncio.run(runtime.run("用第一个", session_id=first["session_id"]))
    final = asyncio.run(runtime.run("确认执行", session_id=first["session_id"]))

    rendered = final["metadata"]["rendered_execution"]
    assert "上海" in rendered["user_facing_answer"]
    assert "25" in rendered["user_facing_answer"]
    assert "open-meteo" in rendered["data_source_summary"]
    assert final["content"].startswith("上海")


def test_first_level_weather_uses_real_provider_gate(tmp_path, monkeypatch):
    acquire_calls = []

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="天津明天天气",
        )

    async def fake_acquire(request):
        acquire_calls.append(request)
        manifest = SkillManifest(
            skill_id="weather_forecast",
            name="Weather Forecast",
            platform="weather",
            category="forecast",
            created_at="2026-04-25T00:00:00Z",
            updated_at="2026-04-25T00:00:00Z",
        )
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.LOCAL_HIT,
            skill_id=manifest.skill_id,
            manifest=manifest,
        )

    async def fake_execute(
        self, *, prompt, run_id, acquisition_payload, policy_evidence
    ):
        return True, "天津 2026-04-26 天气：12~23°C。", {
            "status": "completed",
            "skill_id": acquisition_payload.get("skill_id"),
            "inputs": {"query": prompt},
            "policy_evidence": policy_evidence,
            "rendered_execution": {
                "user_facing_answer": "天津 2026-04-26 天气：12~23°C。",
                "data_source_summary": "open-meteo",
                "limitations": [],
            },
            "provider_failure": {},
        }

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(ChatAgentRuntime, "_execute_acquired_first_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    result = asyncio.run(runtime.run("查一下天津明天天气"))

    assert result["status"] == "success"
    assert result["metadata"]["route_type"] == "first_level_route"
    assert acquire_calls[0]["query"] == "天津明天天气"
    assert result["metadata"]["execution"]["skill_id"] == "weather_forecast"
    assert "open-meteo" in result["metadata"]["rendered_execution"]["data_source_summary"]


def test_first_level_weather_clean_env_uses_default_open_meteo_execution(tmp_path, monkeypatch):
    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="查一下上海明天天气",
        )

    async def fake_acquire(request):
        assert request["query"] == "查一下上海明天天气"
        manifest = SkillManifest(
            skill_id="skills/default/open-meteo-weather",
            name="open-meteo-weather",
            platform="weather",
            category="forecast",
            source_type="local_default",
            source_ref="skills/default/open-meteo-weather",
            adapter_name="open_meteo",
            created_at="2026-04-26T00:00:00Z",
            updated_at="2026-04-26T00:00:00Z",
        )
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.LOCAL_HIT,
            skill_id=manifest.skill_id,
            manifest=manifest,
            source_ref=manifest.source_ref,
        )

    async def fake_execute(
        self, *, prompt, run_id, acquisition_payload, policy_evidence
    ):
        assert acquisition_payload["skill_id"] == "skills/default/open-meteo-weather"
        return True, "上海 2026-04-27 天气：15~27°C。数据源：open-meteo。", {
            "status": "completed",
            "skill_id": acquisition_payload["skill_id"],
            "inputs": {"query": prompt},
            "policy_evidence": policy_evidence,
            "rendered_execution": {
                "user_facing_answer": "上海 2026-04-27 天气：15~27°C。数据源：open-meteo。",
                "data_source_summary": "open-meteo",
                "limitations": [],
            },
            "provider_failure": {},
        }

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(ChatAgentRuntime, "_execute_acquired_first_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    result = asyncio.run(runtime.run("查一下上海明天天气"))

    assert result["status"] == "success"
    assert result["metadata"]["route_type"] == "first_level_route"
    assert result["metadata"]["acquisition"]["status"] == "local_hit"
    assert result["metadata"]["acquisition"]["skill_id"] == "skills/default/open-meteo-weather"
    assert result["metadata"]["execution"]["status"] == "completed"
    assert "open-meteo" in result["metadata"]["rendered_execution"]["data_source_summary"]


def test_first_level_weather_records_geo_resolver_evidence(tmp_path, monkeypatch):
    async def fake_resolvers(*, inputs, manifest=None, resolver_declarations=None):
        resolved = dict(inputs)
        resolved["adapter_config"] = {
            "location": "Tianjin",
            "latitude": 39.3434,
            "longitude": 117.3616,
            "timezone": "Asia/Shanghai",
        }
        return resolved, [
            {
                "resolver_type": "geo_coordinates",
                "canonical_name": "Tianjin",
                "latitude": 39.3434,
                "longitude": 117.3616,
                "timezone": "Asia/Shanghai",
                "confidence": 0.9,
                "source": "test_fake_geo",
            }
        ], []

    async def fake_execute(self, *, skill_id, inputs, run_id):
        assert inputs["adapter_config"]["latitude"] == 39.3434
        return type(
            "Result",
            (),
            {
                "success": True,
                "status": "completed",
                "output": '{"steps":[{"output":"{\\"records\\":[{\\"id\\":\\"w1\\",\\"title\\":\\"Tianjin weather\\",\\"location\\":\\"Tianjin\\",\\"extra\\":{\\"provider\\":\\"open-meteo\\",\\"temperature_max\\":23,\\"temperature_min\\":12,\\"date\\":\\"2026-04-27\\"}}]}"}],"summary":"ok","result_path":"/tmp/r.json"}',
                "error": "",
                "error_summary": "",
            },
        )()

    monkeypatch.setattr(chat_module, "apply_resolvers", fake_resolvers)
    monkeypatch.setattr(chat_module.SkillEngineExecuteTool, "execute", fake_execute)
    runtime = _runtime(tmp_path)
    manifest = {
        "skill_id": "skills/default/open-meteo-weather",
        "name": "open-meteo-weather",
        "platform": "weather",
        "category": "forecast",
        "source_type": "local_default",
        "resolvers": [{"type": "geo_coordinates", "source_fields": ["query"], "required": True}],
        "execution_policy": {"timeout_seconds": 30},
    }

    ok, content, metadata = asyncio.run(
        runtime._execute_acquired_first_level_skill(
            prompt="查一下天津明天天气",
            run_id="run_tianjin_weather",
            acquisition_payload={"skill_id": manifest["skill_id"], "manifest": manifest},
            policy_evidence={},
        )
    )

    assert ok is True
    assert "Tianjin" in content
    assert metadata["policy_evidence"]["resolver_evidence"][0]["resolver_type"] == "geo_coordinates"
    assert metadata["inputs"]["adapter_config"]["longitude"] == 117.3616


def test_recoverable_first_level_failure_enters_execution_recovery_pending(tmp_path, monkeypatch):
    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="查一下天津明天天气",
        )

    async def fake_acquire(_request):
        manifest = SkillManifest(
            skill_id="skills/default/open-meteo-weather",
            name="open-meteo-weather",
            platform="weather",
            category="forecast",
            created_at="2026-04-26T00:00:00Z",
            updated_at="2026-04-26T00:00:00Z",
        )
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.LOCAL_HIT,
            skill_id=manifest.skill_id,
            manifest=manifest,
        )

    async def fake_execute(self, *, prompt, run_id, acquisition_payload, policy_evidence):
        failure = {
            "failure_type": "provider_timeout",
            "error_code": "first_level_execution_timeout",
            "message": "provider timed out",
            "recoverable": True,
        }
        return False, self._render_failure_response(failure), {
            "status": "failed",
            "skill_id": acquisition_payload["skill_id"],
            "inputs": {"query": prompt},
            "failure_evidence": failure,
            "recoverable": True,
            "recovery_options": ["wait", "retry", "cancel"],
            "policy_evidence": policy_evidence,
            "provider_failure": failure,
        }

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(ChatAgentRuntime, "_execute_acquired_first_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    result = asyncio.run(runtime.run("查一下天津明天天气"))

    assert result["status"] == "waiting_input"
    assert result["metadata"]["pending_state"] == "execution_recovery_choice"
    assert "provider timed out" in result["content"]
    assert "retry" in result["metadata"]["recovery_options"]
    assert runtime._pending_state(result["session_id"])["state_type"] == "execution_recovery_choice"


def test_first_level_local_life_route_boundary_uses_generic_execution(tmp_path, monkeypatch):
    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="帮我找北京故宫附近适合带孩子吃饭和玩的地方",
            classification=NaturalLanguageClassificationDecision(
                route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
                confidence=0.82,
                reason="Corrected to first-level route because one first-level capability is sufficient.",
                candidate_need_summary="北京故宫附近亲子吃饭和游玩检索",
                suggested_required_inputs=["query"],
                whether_first_level_is_enough=True,
                classifier_source=NaturalLanguageClassifierSource.FALLBACK,
                fallback_reason=(
                    "first_level_capability_sufficiency_correction:"
                    "local_first_level_manifest:skills/default/meituan-travel"
                ),
            ),
        )

    async def fake_acquire(request):
        assert request["query"] == "帮我找北京故宫附近适合带孩子吃饭和玩的地方"
        manifest = SkillManifest(
            skill_id="skills/default/meituan-travel",
            name="meituan-travel",
            platform="meituan",
            category="food",
            source_type="local_default",
            source_ref="skills/default/meituan-travel",
            created_at="2026-04-26T00:00:00Z",
            updated_at="2026-04-26T00:00:00Z",
            capabilities={
                "domains": ["local_life", "travel"],
                "resources": ["food", "restaurant", "attraction", "leisure"],
                "intents": ["search", "recommend"],
            },
        )
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.LOCAL_HIT,
            skill_id=manifest.skill_id,
            manifest=manifest,
            source_ref=manifest.source_ref,
        )

    async def fake_execute(
        self, *, prompt, run_id, acquisition_payload, policy_evidence
    ):
        assert acquisition_payload["skill_id"] == "skills/default/meituan-travel"
        return True, "已完成执行，返回 1 条结果。", {
            "status": "completed",
            "skill_id": acquisition_payload["skill_id"],
            "inputs": {"query": prompt},
            "policy_evidence": policy_evidence,
            "rendered_execution": {
                "user_facing_answer": "已完成执行，返回 1 条结果。",
                "data_source_summary": "meituan",
                "limitations": [],
            },
            "provider_failure": {},
        }

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(ChatAgentRuntime, "_execute_acquired_first_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    result = asyncio.run(runtime.run("帮我找北京故宫附近适合带孩子吃饭和玩的地方"))

    assert result["status"] == "success"
    assert result["metadata"]["route_type"] == "first_level_route"
    assert result["metadata"].get("pending_state") != "candidate_confirmation"
    assert result["metadata"]["route_correction_reason"].startswith(
        "first_level_capability_sufficiency_correction"
    )
    assert result["metadata"]["first_level_sufficient"] is True
    assert result["metadata"]["acquisition"]["status"] == "local_hit"
    assert result["metadata"]["acquisition"]["skill_id"] == "skills/default/meituan-travel"
    assert result["metadata"]["execution"]["skill_id"] == "skills/default/meituan-travel"


def test_mock_weather_provider_is_not_success_in_real_mode(tmp_path, monkeypatch):
    async def fake_route(_request):
        return _candidate_route(required_inputs=["query"])

    mock_result = {
        "provider": "mock-weather",
        "records": [
            {
                "title": "上海 mock 天气",
                "location": "上海",
                "extra": {"provider": "mock-weather", "temperature_max": 25},
            }
        ],
        "errors": [],
    }

    async def fake_execute(request):
        return SecondLevelSkillExecutionResult(
            second_level_skill_id=request["second_level_skill_id"],
            run_id="run_mock_weather",
            output_summary={
                "success": True,
                "first_level_results": [
                    {"steps": [{"output": __import__("json").dumps(mock_result, ensure_ascii=False)}]}
                ],
            },
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "execute_second_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("查一下上海明天天气"))
    asyncio.run(runtime.run("确认", session_id=first["session_id"]))
    final = asyncio.run(runtime.run("确认执行", session_id=first["session_id"]))

    rendered = final["metadata"]["rendered_execution"]
    assert final["metadata"]["pending_state"] == "execution_recovery_choice"
    assert final["metadata"]["execution"]["status"] == "failed"
    assert "mock_provider_rejected" in rendered["limitations"]
    assert "未作为成功结果" in rendered["user_facing_answer"]


def test_empty_real_weather_provider_is_not_success(tmp_path, monkeypatch):
    async def fake_route(_request):
        return _candidate_route(required_inputs=["query"])

    empty_result = {"provider": "open-meteo", "records": [], "errors": []}

    async def fake_execute(request):
        return SecondLevelSkillExecutionResult(
            second_level_skill_id=request["second_level_skill_id"],
            run_id="run_empty_weather",
            output_summary={
                "success": True,
                "first_level_results": [
                    {"steps": [{"output": __import__("json").dumps(empty_result, ensure_ascii=False)}]}
                ],
            },
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "execute_second_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("查一下上海明天天气"))
    asyncio.run(runtime.run("确认", session_id=first["session_id"]))
    final = asyncio.run(runtime.run("确认执行", session_id=first["session_id"]))

    assert final["metadata"]["pending_state"] == "execution_recovery_choice"
    assert final["metadata"]["execution"]["status"] == "failed"
    assert "provider_empty_result" in final["metadata"]["rendered_execution"]["limitations"]


def test_complex_execution_renderer_includes_travel_result_not_only_weather(tmp_path, monkeypatch):
    async def fake_route(_request):
        return _candidate_route(required_inputs=["query"])

    weather_result = {
        "provider": "open-meteo",
        "records": [
            {
                "title": "杭州 2026-05-02 天气预报",
                "location": "杭州",
                "extra": {
                    "date": "2026-05-02",
                    "temperature_max": 24,
                    "temperature_min": 16,
                    "provider": "open-meteo",
                },
            }
        ],
    }
    travel_result = {
        "provider": "meituan-travel",
        "records": [
            {
                "title": "杭州亲子两日游完整行程",
                "extra": {
                    "cli_output": (
                        "Day 1 行程：西湖和河坊街；酒店：湖滨商圈；"
                        "餐饮：午餐选择本地餐厅；路线：酒店到西湖再到河坊街。"
                    )
                },
            }
        ],
    }

    async def fake_execute(request):
        return SecondLevelSkillExecutionResult(
            second_level_skill_id=request["second_level_skill_id"],
            run_id="run_complex",
            output_summary={
                "success": True,
                "first_level_results": [
                    {"steps": [{"output": __import__("json").dumps(weather_result, ensure_ascii=False)}]},
                    {"steps": [{"output": __import__("json").dumps(travel_result, ensure_ascii=False)}]},
                ],
            },
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "execute_second_level_skill", fake_execute)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("我5月2日到5月3日想带一个孩子去杭州玩两天，帮我安排完整行程。"))
    asyncio.run(runtime.run("用第一个", session_id=first["session_id"]))
    final = asyncio.run(runtime.run("确认执行", session_id=first["session_id"]))

    answer = final["metadata"]["rendered_execution"]["user_facing_answer"]
    assert "天气" in answer
    assert "行程" in answer
    assert "酒店" in answer
    assert "餐饮" in answer
    assert "路线" in answer


def _install_executing_second_level(monkeypatch, execute_result=None):
    calls = []

    async def fake_route(_request):
        return _candidate_route()

    async def fake_execute(request):
        calls.append(request)
        if execute_result is not None:
            return execute_result
        return SecondLevelSkillExecutionResult(
            second_level_skill_id=request["second_level_skill_id"],
            run_id="run_exec",
            output_summary={"ok": True},
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "execute_second_level_skill", fake_execute)
    return calls


def _reach_post_execution_review(runtime: ChatAgentRuntime):
    first = asyncio.run(runtime.run("帮我安排周末天气判断"))
    asyncio.run(runtime.run("确认", session_id=first["session_id"]))
    final = asyncio.run(runtime.run("确认执行", session_id=first["session_id"]))
    return first, final


def test_structured_execution_failure_enters_post_execution_review(tmp_path, monkeypatch):
    _install_executing_second_level(
        monkeypatch,
        SecondLevelSkillFailure(
            stage=SecondLevelFailureStage.EXECUTION_FAILED,
            error_code="EXEC_FAILED",
            message="execution failed",
            details={"reason": "bad provider"},
            recoverable=True,
            run_id="run_failed",
        ),
    )
    runtime = _runtime(tmp_path)

    first, final = _reach_post_execution_review(runtime)

    assert final["status"] == "waiting_input"
    assert final["metadata"]["pending_state"] == "execution_recovery_choice"
    pending = runtime._pending_state(first["session_id"])
    assert pending["metadata"]["failure_evidence"]["error_code"] == "EXEC_FAILED"


def test_post_execution_save_calls_personal_space_and_clears_pending(tmp_path, monkeypatch):
    _install_executing_second_level(monkeypatch)
    save_calls = []

    def fake_save(request):
        save_calls.append(request)
        return PersonalAssetResult(asset=_asset())

    monkeypatch.setattr(chat_module, "save_second_level_skill_asset", fake_save)
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)

    saved = asyncio.run(runtime.run("保存，以后复用", session_id=first["session_id"]))

    assert saved["status"] == "success"
    assert saved["metadata"]["personal_asset"]["asset_id"] == "psa_saved"
    assert save_calls[0]["source_second_level_skill_id"] == "sls_weather"
    assert save_calls[0]["user_id"] == "default_user"
    assert save_calls[0]["last_successful_inputs"]["query"] == "安排周末天气判断"
    assert runtime._pending_state(first["session_id"]) == {}


def test_post_execution_save_failure_is_structured(tmp_path, monkeypatch):
    _install_executing_second_level(monkeypatch)

    def fake_save(_request):
        return PersonalAssetFailure(
            stage=PersonalAssetFailureStage.SECOND_LEVEL_VALIDATION_FAILED,
            error_code="SECOND_LEVEL_SKILL_NOT_REUSABLE",
            message="not reusable",
            details={"status": "disabled"},
            recoverable=True,
        )

    monkeypatch.setattr(chat_module, "save_second_level_skill_asset", fake_save)
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)

    saved = asyncio.run(runtime.run("save it", session_id=first["session_id"]))

    assert saved["status"] == "failed"
    assert saved["metadata"]["save_failure"]["error_code"] == "SECOND_LEVEL_SKILL_NOT_REUSABLE"
    assert runtime._pending_state(first["session_id"])["state_type"] == "post_execution_review"


def test_post_execution_save_blocked_after_failed_execution(tmp_path, monkeypatch):
    _install_executing_second_level(
        monkeypatch,
        SecondLevelSkillFailure(
            stage=SecondLevelFailureStage.EXECUTION_FAILED,
            error_code="EXEC_FAILED",
            message="execution failed",
            recoverable=True,
            run_id="run_failed",
        ),
    )
    save_calls = []
    monkeypatch.setattr(
        chat_module,
        "save_second_level_skill_asset",
        lambda request: save_calls.append(request) or PersonalAssetResult(asset=_asset()),
    )
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)

    saved = asyncio.run(runtime.run("保存", session_id=first["session_id"]))

    assert saved["status"] == "waiting_input"
    assert saved["metadata"]["pending_state"] == "execution_recovery_choice"
    assert save_calls == []


def test_post_execution_no_save_clears_pending_without_asset(tmp_path, monkeypatch):
    _install_executing_second_level(monkeypatch)
    save_calls = []
    monkeypatch.setattr(
        chat_module,
        "save_second_level_skill_asset",
        lambda request: save_calls.append(request) or PersonalAssetResult(asset=_asset()),
    )
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)

    ended = asyncio.run(runtime.run("不保存，结束", session_id=first["session_id"]))

    assert ended["status"] == "success"
    assert save_calls == []
    assert runtime._pending_state(first["session_id"]) == {}


def test_post_execution_adjustment_generates_candidate_confirmation(tmp_path, monkeypatch):
    _install_executing_second_level(monkeypatch)
    adjust_calls = []

    async def fake_auto_compose(request):
        adjust_calls.append(request)
        return _auto_compose_result()

    monkeypatch.setattr(chat_module, "auto_compose_second_level_skill", fake_auto_compose)
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)
    runtime._dialog_intent_classifier = lambda _text, _pending: DialogIntentDecision(
        intent=DialogIntentType.ADJUSTMENT_REQUEST,
        confidence=0.9,
        reason="User requests an adjusted candidate.",
        source=NaturalLanguageClassifierSource.LLM,
        safe_to_advance=True,
    )

    adjusted = asyncio.run(runtime.run("不满意，改成同时给出穿衣建议", session_id=first["session_id"]))

    assert adjusted["status"] == "waiting_input"
    assert adjusted["metadata"]["pending_state"] == "candidate_confirmation"
    assert "穿衣建议" in adjust_calls[0]["user_need"]
    assert adjust_calls[0]["max_first_level_skills"] >= 2
    assert adjust_calls[0]["validation_inputs"]["query"]
    pending = runtime._pending_state(first["session_id"])
    assert pending["candidate"]["second_level_skill_id"] == "sls_adjusted"
    assert pending["candidate"]["source"] == "auto_composed"


def test_adjusted_candidate_confirmation_continues_to_execution(tmp_path, monkeypatch):
    execute_calls = _install_executing_second_level(monkeypatch)

    async def fake_auto_compose(_request):
        return _auto_compose_result()

    monkeypatch.setattr(chat_module, "auto_compose_second_level_skill", fake_auto_compose)
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)
    runtime._dialog_intent_classifier = lambda _text, _pending: DialogIntentDecision(
        intent=DialogIntentType.ADJUSTMENT_REQUEST
        if (_pending.get("state_type") == NaturalLanguagePendingStateType.POST_EXECUTION_REVIEW.value)
        else DialogIntentType.CONFIRM_CANDIDATE
        if (_pending.get("state_type") == NaturalLanguagePendingStateType.CANDIDATE_CONFIRMATION.value)
        else DialogIntentType.CONFIRM_EXECUTION,
        confidence=0.9,
        reason="Test policy advances adjustment flow.",
        source=NaturalLanguageClassifierSource.LLM,
        safe_to_advance=True,
    )
    asyncio.run(runtime.run("调整一下，增加穿衣建议", session_id=first["session_id"]))
    confirmed = asyncio.run(runtime.run("确认", session_id=first["session_id"]))
    executed = asyncio.run(runtime.run("确认执行", session_id=first["session_id"]))

    assert confirmed["metadata"]["pending_state"] == "parameter_confirmation"
    assert execute_calls[-1]["second_level_skill_id"] == "sls_adjusted"
    assert executed["metadata"]["pending_state"] == "post_execution_review"


def test_adjustment_generation_failure_is_structured(tmp_path, monkeypatch):
    _install_executing_second_level(monkeypatch)

    async def fake_auto_compose(_request):
        return SecondLevelAutoCompositionFailure(
            stage=SecondLevelAutoCompositionFailureStage.LLM_UNAVAILABLE,
            error_code="LLM_UNAVAILABLE",
            message="LLM unavailable",
            recoverable=True,
        )

    monkeypatch.setattr(chat_module, "auto_compose_second_level_skill", fake_auto_compose)
    runtime = _runtime(tmp_path)
    first, _final = _reach_post_execution_review(runtime)
    runtime._dialog_intent_classifier = lambda _text, _pending: DialogIntentDecision(
        intent=DialogIntentType.ADJUSTMENT_REQUEST,
        confidence=0.9,
        reason="User requests an adjusted candidate.",
        source=NaturalLanguageClassifierSource.LLM,
        safe_to_advance=True,
    )

    adjusted = asyncio.run(runtime.run("不满意，调整一下", session_id=first["session_id"]))

    assert adjusted["status"] == "failed"
    assert adjusted["metadata"]["adjustment_failure"]["error_code"] == "LLM_UNAVAILABLE"
    assert runtime._pending_state(first["session_id"])["state_type"] == "post_execution_review"


def test_saved_asset_can_be_listed_and_routed_from_personal_space(tmp_path):
    from modules.personal_space.service import PersonalSpaceService
    from modules.personal_space.store import PersonalSpaceStore
    from modules.skill_lifecycle.skill_registry.natural_language_routing_service import (
        NaturalLanguageRoutingService,
    )

    definition = _definition("sls_weather")
    service = PersonalSpaceService(
        store=PersonalSpaceStore(tmp_path / "personal_space.db"),
        load_second_level_skill=lambda _skill_id: definition,
    )
    saved = service.save_second_level_skill_asset(
        {
            "user_id": "default_user",
            "source_second_level_skill_id": "sls_weather",
            "display_name": "天气判断",
            "description": "复用天气判断能力",
            "tags": ["天气"],
        }
    )
    listed = service.list_second_level_skill_assets("default_user")
    detailed = service.get_second_level_skill_asset(saved.asset.asset_id, "default_user")
    routing = NaturalLanguageRoutingService(
        list_personal_assets=lambda user_id: service.list_second_level_skill_assets(user_id),
        load_second_level_skill=lambda _skill_id: definition,
        llm_classifier=lambda _request, _context: NaturalLanguageClassificationDecision(
            route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            confidence=0.9,
            reason="test fake LLM personal-space route",
            candidate_need_summary="saved asset reuse",
            suggested_required_inputs=["query"],
            whether_existing_second_level_may_match=True,
            whether_first_level_is_enough=False,
        ),
        second_level_root=tmp_path / "empty_second_level",
    )
    routing._guardrail_route = lambda _text: (
        NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
        "test fake guardrail",
    )

    result = asyncio.run(
        routing.route(
                {
                "user_input": "帮我复用天气判断能力并给建议",
                    "user_id": "default_user",
                    "allow_auto_compose_fallback": False,
                    "min_candidate_score": 0.0,
                }
        )
    )

    assert listed.items[0].asset_id == saved.asset.asset_id
    assert detailed.asset.source_second_level_skill_id == "sls_weather"
    assert result.candidates[0].source == SecondLevelCandidateSource.PERSONAL_SPACE_ASSET


def test_first_level_route_calls_acquisition(tmp_path, monkeypatch):
    calls = []

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="天气能力",
            classification_reason="first-level",
        )

    async def fake_acquire(request):
        calls.append(request)
        manifest = SkillManifest(
            skill_id="weather_forecast",
            name="Weather Forecast",
            platform="weather",
            category="forecast",
            created_at="2026-04-25T00:00:00Z",
            updated_at="2026-04-25T00:00:00Z",
        )
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.LOCAL_HIT,
            skill_id=manifest.skill_id,
            manifest=manifest,
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(
        ChatAgentRuntime,
        "_execute_acquired_first_level_skill",
        _fake_first_level_execution,
    )
    runtime = _runtime(tmp_path)

    result = asyncio.run(runtime.run("帮我看看天气"))

    assert result["status"] == "success"
    assert calls[0]["query"] == "天气能力"
    assert calls[0]["verification_inputs"]["query"] == "天气能力"
    assert result["metadata"]["acquisition"]["status"] == "local_hit"
    assert result["metadata"]["execution"]["status"] == "completed"
    assert result["metadata"]["policy_evidence"]["policy_source"] in {
        "deterministic_guardrail",
        "fallback",
        "test_fake",
    }


def test_first_level_default_skill_uses_same_acquisition_execution_path(tmp_path, monkeypatch):
    calls = []

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="亲子餐饮和本地生活建议",
            classification_reason="first-level-default-skill",
        )

    async def fake_acquire(request):
        calls.append(request)
        manifest = SkillManifest(
            skill_id="meituan-travel",
            name="Meituan Travel",
            platform="local_life",
            category="travel",
            created_at="2026-04-25T00:00:00Z",
            updated_at="2026-04-25T00:00:00Z",
        )
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.LOCAL_HIT,
            skill_id=manifest.skill_id,
            manifest=manifest,
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(
        ChatAgentRuntime,
        "_execute_acquired_first_level_skill",
        _fake_first_level_execution,
    )
    runtime = _runtime(tmp_path)

    result = asyncio.run(runtime.run("帮我找北京故宫附近适合带孩子吃饭和玩的地方"))

    assert result["status"] == "success"
    assert calls[0]["query"] == "亲子餐饮和本地生活建议"
    assert calls[0]["verification_inputs"]["query"] == "亲子餐饮和本地生活建议"
    assert result["metadata"]["route_type"] == "first_level_route"
    assert result["metadata"]["execution"]["skill_id"] == "meituan-travel"
    assert result["metadata"]["policy_evidence"]["policy_source"] in {
        "deterministic_guardrail",
        "fallback",
        "test_fake",
    }


def test_first_level_remote_pending_is_not_successful_execution(tmp_path, monkeypatch):
    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="远程能力",
        )

    async def fake_acquire(_request):
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED,
            source_type=SkillSourceType.SKILLSMP,
            source_ref="remote/weather",
            pending_remote_candidate=PendingRemoteCandidate(
                source_type=SkillSourceType.SKILLSMP,
                source_ref="remote/weather",
                name="Remote Weather",
            ),
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(
        ChatAgentRuntime,
        "_execute_acquired_first_level_skill",
        _fake_first_level_execution,
    )
    runtime = _runtime(tmp_path)

    result = asyncio.run(runtime.run("帮我获取远程天气能力"))

    assert result["status"] == "waiting_input"
    assert result["metadata"]["pending_state"] == "remote_confirmation"
    assert "execution" not in result["metadata"]


def test_remote_pending_ambiguous_reply_does_not_confirm_or_clear_pending(tmp_path, monkeypatch):
    calls = []

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="远程能力",
        )

    async def fake_acquire(request):
        calls.append(request)
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED,
            source_type=SkillSourceType.SKILLSMP,
            source_ref="remote/weather",
            pending_remote_candidate=PendingRemoteCandidate(
                source_type=SkillSourceType.SKILLSMP,
                source_ref="remote/weather",
                name="Remote Weather",
            ),
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(
        ChatAgentRuntime,
        "_execute_acquired_first_level_skill",
        _fake_first_level_execution,
    )
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我获取远程天气能力"))
    second = asyncio.run(runtime.run("这是什么风险", session_id=first["session_id"]))

    assert len(calls) == 1
    assert second["status"] == "waiting_input"
    assert second["metadata"]["pending_state"] == "remote_confirmation"
    assert second["metadata"]["confirmation_required"] is True
    assert second["metadata"]["no_execution_until_confirmed"] is True
    assert runtime._pending_state(first["session_id"])["state_type"] == "remote_confirmation"


def test_remote_pending_explicit_confirm_and_reject_continue_safely(tmp_path, monkeypatch):
    calls = []

    async def fake_acquire(request):
        calls.append(request)
        if request.get("remote_confirmation") == "confirm":
            return SkillAcquisitionResult(
                status=SkillAcquisitionStatus.LOCAL_HIT,
                skill_id="remote_weather",
            )
        if request.get("remote_confirmation") == "reject":
            return SkillAcquisitionResult(
                status=SkillAcquisitionStatus.FAILED,
                failure="remote install rejected",
            )
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED,
            source_type=SkillSourceType.SKILLSMP,
            source_ref="remote/weather",
            pending_remote_candidate=PendingRemoteCandidate(
                source_type=SkillSourceType.SKILLSMP,
                source_ref="remote/weather",
                name="Remote Weather",
            ),
        )

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="远程能力",
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(
        ChatAgentRuntime,
        "_execute_acquired_first_level_skill",
        _fake_first_level_execution,
    )
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我获取远程天气能力"))
    confirmed = asyncio.run(runtime.run("确认安装", session_id=first["session_id"]))

    assert confirmed["status"] == "success"
    assert calls[-1]["remote_confirmation"] == "confirm"

    other = _runtime(tmp_path / "reject")
    rejected_first = asyncio.run(other.run("帮我获取远程天气能力"))
    rejected = asyncio.run(other.run("取消", session_id=rejected_first["session_id"]))

    assert rejected["status"] == "failed"
    assert calls[-1]["remote_confirmation"] == "reject"


def test_dependency_pending_ambiguous_reply_does_not_confirm_or_clear_pending(tmp_path, monkeypatch):
    calls = []

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="依赖能力",
        )

    async def fake_acquire(request):
        calls.append(request)
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED,
            skill_id="weather_forecast",
            pending_dependency_plan=PendingDependencyPlan(
                plan_id="plan_1",
                skill_id="weather_forecast",
                dependencies=["requests"],
            ),
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(
        ChatAgentRuntime,
        "_execute_acquired_first_level_skill",
        _fake_first_level_execution,
    )
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我验证依赖能力"))
    second = asyncio.run(runtime.run("等等，为什么需要这个", session_id=first["session_id"]))

    assert len(calls) == 1
    assert second["status"] == "waiting_input"
    assert second["metadata"]["pending_state"] == "dependency_confirmation"
    assert second["metadata"]["confirmation_required"] is True
    assert second["metadata"]["no_execution_until_confirmed"] is True
    assert runtime._pending_state(first["session_id"])["state_type"] == "dependency_confirmation"


def test_dependency_pending_explicit_confirm_and_reject_continue_safely(tmp_path, monkeypatch):
    calls = []

    async def fake_acquire(request):
        calls.append(request)
        if request.get("dependency_confirmation") == "confirm":
            return SkillAcquisitionResult(
                status=SkillAcquisitionStatus.LOCAL_HIT,
                skill_id="weather_forecast",
            )
        if request.get("dependency_confirmation") == "reject":
            return SkillAcquisitionResult(
                status=SkillAcquisitionStatus.FAILED,
                failure="dependency install rejected",
            )
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED,
            skill_id="weather_forecast",
            pending_dependency_plan=PendingDependencyPlan(
                plan_id="plan_1",
                skill_id="weather_forecast",
                dependencies=["requests"],
            ),
        )

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="依赖能力",
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    monkeypatch.setattr(
        ChatAgentRuntime,
        "_execute_acquired_first_level_skill",
        _fake_first_level_execution,
    )
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我验证依赖能力"))
    confirmed = asyncio.run(runtime.run("确认", session_id=first["session_id"]))

    assert confirmed["status"] == "success"
    assert calls[-1]["dependency_confirmation"] == "confirm"

    other = _runtime(tmp_path / "reject_dependency")
    rejected_first = asyncio.run(other.run("帮我验证依赖能力"))
    rejected = asyncio.run(other.run("不要", session_id=rejected_first["session_id"]))

    assert rejected["status"] == "failed"
    assert calls[-1]["dependency_confirmation"] == "reject"


def test_stream_uses_p2_6b_for_remote_pending_safety(tmp_path, monkeypatch):
    calls = []

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="远程能力",
        )

    async def fake_acquire(request):
        calls.append(request)
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED,
            source_type=SkillSourceType.SKILLSMP,
            source_ref="remote/weather",
            pending_remote_candidate=PendingRemoteCandidate(
                source_type=SkillSourceType.SKILLSMP,
                source_ref="remote/weather",
                name="Remote Weather",
            ),
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    runtime = _runtime(tmp_path)

    first_events = _collect_stream_events(
        asyncio.run(runtime.stream("帮我获取远程天气能力"))
    )
    session_id = first_events[-1]["session_id"]
    second_events = _collect_stream_events(
        asyncio.run(runtime.stream("这是什么", session_id=session_id))
    )

    assert [event["type"] for event in first_events] == ["start", "requires_input"]
    assert second_events[-1]["type"] == "requires_input"
    assert second_events[-1]["metadata"]["pending_state"] == "remote_confirmation"
    assert len(calls) == 1


def test_stream_uses_p2_6b_for_dependency_pending_safety(tmp_path, monkeypatch):
    calls = []

    async def fake_route(_request):
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
            first_level_query="依赖能力",
        )

    async def fake_acquire(request):
        calls.append(request)
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED,
            skill_id="weather_forecast",
            pending_dependency_plan=PendingDependencyPlan(
                plan_id="plan_1",
                skill_id="weather_forecast",
                dependencies=["agent-browser"],
            ),
        )

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    monkeypatch.setattr(chat_module, "acquire_first_level_skill", fake_acquire)
    runtime = _runtime(tmp_path)

    first_events = _collect_stream_events(asyncio.run(runtime.stream("帮我验证依赖能力")))
    session_id = first_events[-1]["session_id"]
    second_events = _collect_stream_events(
        asyncio.run(runtime.stream("为什么要装这个", session_id=session_id))
    )

    assert [event["type"] for event in first_events] == ["start", "requires_input"]
    assert second_events[-1]["type"] == "requires_input"
    assert second_events[-1]["metadata"]["pending_state"] == "dependency_confirmation"
    assert len(calls) == 1


def test_stream_uses_p2_6b_for_second_level_and_clarification(tmp_path, monkeypatch):
    requests = []

    async def fake_route(request):
        requests.append(request)
        if "帮我处理一下" in request["user_input"] and len(requests) == 1:
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.CLARIFICATION_REQUIRED,
                route_type=NaturalLanguageRouteType.CLARIFICATION_REQUIRED,
                next_action=NaturalLanguageNextAction.CLARIFY,
                clarification_questions=["请补充目标。"],
            )
        return _candidate_route()

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    runtime = _runtime(tmp_path)

    first_events = _collect_stream_events(asyncio.run(runtime.stream("帮我处理一下")))
    session_id = first_events[-1]["session_id"]
    second_events = _collect_stream_events(
        asyncio.run(runtime.stream("整理天气信息", session_id=session_id))
    )

    assert first_events[-1]["type"] == "requires_input"
    assert first_events[-1]["metadata"]["pending_state"] == "clarification"
    assert second_events[-1]["type"] == "requires_input"
    assert second_events[-1]["metadata"]["pending_state"] == "candidate_confirmation"
    assert requests[1]["pending_state_summary"]["state_type"] == "clarification"


def test_stream_supports_post_execution_review_and_end(tmp_path, monkeypatch):
    _install_executing_second_level(monkeypatch)
    runtime = _runtime(tmp_path)

    first_events = _collect_stream_events(asyncio.run(runtime.stream("帮我安排周末天气判断")))
    session_id = first_events[-1]["session_id"]
    _collect_stream_events(asyncio.run(runtime.stream("确认", session_id=session_id)))
    execution_events = _collect_stream_events(
        asyncio.run(runtime.stream("确认执行", session_id=session_id))
    )
    end_events = _collect_stream_events(
        asyncio.run(runtime.stream("不保存，结束", session_id=session_id))
    )

    assert execution_events[-1]["type"] == "requires_input"
    assert execution_events[-1]["metadata"]["pending_state"] == "post_execution_review"
    assert end_events[-1]["type"] == "complete"
    assert runtime._pending_state(session_id) == {}


def test_clarification_continuation_reroutes_with_pending_context(tmp_path, monkeypatch):
    requests = []

    async def fake_route(request):
        requests.append(request)
        if len(requests) == 1:
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.CLARIFICATION_REQUIRED,
                route_type=NaturalLanguageRouteType.CLARIFICATION_REQUIRED,
                next_action=NaturalLanguageNextAction.CLARIFY,
                clarification_questions=["请补充目标。"],
            )
        return _candidate_route()

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我处理一下"))
    second = asyncio.run(runtime.run("整理天气信息", session_id=first["session_id"]))

    assert first["status"] == "waiting_input"
    assert second["status"] == "waiting_input"
    assert requests[1]["pending_state_summary"]["state_type"] == "clarification"


def test_vague_arrangement_persists_clarification_pending(tmp_path, monkeypatch):
    requests = []

    async def fake_route(request):
        requests.append(request)
        if len(requests) == 1:
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.CLARIFICATION_REQUIRED,
                route_type=NaturalLanguageRouteType.CLARIFICATION_REQUIRED,
                next_action=NaturalLanguageNextAction.CLARIFY,
                clarification_questions=["请补充要安排什么事情。"],
            )
        return _candidate_route()

    monkeypatch.setattr(chat_module, "route_natural_language_interaction", fake_route)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我安排一下"))
    assert first["status"] == "waiting_input"
    assert first["metadata"]["pending_state"] == "clarification"
    assert runtime._pending_state(first["session_id"])["state_type"] == "clarification"

    second = asyncio.run(
        runtime.run("我下周末想去天津玩两天，带一个孩子", session_id=first["session_id"])
    )

    assert second["metadata"]["pending_state"] == "candidate_confirmation"
    assert requests[1]["pending_state_summary"]["state_type"] == "clarification"


def test_chat_trigger_creation_requires_confirmation(tmp_path, monkeypatch):
    create_calls = []
    asset = _asset("psa_weather")

    def fake_create(request):
        create_calls.append(request)
        return TaskTriggerResult(
            trigger=TaskTrigger(
                trigger_id="trg_weather",
                user_id="default_user",
                asset_id=request["asset_id"],
                trigger_type=TaskTriggerType(request["trigger_type"]),
                schedule=request["schedule"],
                timezone=request["timezone"],
                input_values=request["input_values"],
            )
        )

    monkeypatch.setattr(
        chat_module,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[asset]),
    )
    monkeypatch.setattr(chat_module, "create_task_trigger", fake_create)
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("每天早上 8 点帮我运行这个上海天气能力"))
    assert first["status"] == "waiting_input"
    assert first["metadata"]["pending_state"] == "trigger_confirmation"
    assert create_calls == []

    confirmed = asyncio.run(runtime.run("确认", session_id=first["session_id"]))
    assert confirmed["status"] == "success"
    assert confirmed["metadata"]["trigger_result"]["trigger"]["trigger_id"] == "trg_weather"
    assert create_calls[0]["trigger_type"] == "daily"
    assert create_calls[0]["schedule"]["time_of_day"] == "08:00"
    assert create_calls[0]["input_values"]["query"] == "每天早上 8 点帮我运行这个上海天气能力"
    assert runtime._pending_state(first["session_id"]) == {}


def test_chat_trigger_creation_inherits_saved_asset_inputs(tmp_path, monkeypatch):
    create_calls = []
    asset = _asset(
        "psa_trip",
        default_inputs={"query": "上海亲子两日游安排", "trip_dates": "下周末"},
        last_successful_inputs={
            "query": "上海亲子两日游安排",
            "city": "上海",
            "destination": "上海",
            "trip_dates": "下周末",
        },
    )

    monkeypatch.setattr(
        chat_module,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[asset]),
    )
    monkeypatch.setattr(
        chat_module,
        "create_task_trigger",
        lambda request: create_calls.append(request)
        or TaskTriggerResult(
            trigger=TaskTrigger(
                trigger_id="trg_trip",
                user_id="default_user",
                asset_id=request["asset_id"],
                trigger_type=TaskTriggerType(request["trigger_type"]),
                schedule=request["schedule"],
                timezone=request["timezone"],
                input_values=request["input_values"],
            )
        ),
    )
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("以后每天早上 8 点帮我更新一下这个上海出行安排"))

    assert first["status"] == "waiting_input"
    assert first["metadata"]["pending_state"] == "trigger_confirmation"
    proposed = first["metadata"]["proposed_trigger"]
    assert proposed["input_values"]["trip_dates"] == "下周末"
    assert proposed["input_values"]["city"] == "上海"
    assert proposed["input_values"]["query"] == "上海亲子两日游安排"
    assert "每天早上" not in proposed["input_values"]["query"]
    assert create_calls == []

    confirmed = asyncio.run(runtime.run("确认", session_id=first["session_id"]))

    assert confirmed["status"] == "success"
    assert create_calls[0]["input_values"]["trip_dates"] == "下周末"
    assert create_calls[0]["input_values"]["query"] == "上海亲子两日游安排"


def test_chat_trigger_creation_allows_explicit_input_override(tmp_path, monkeypatch):
    asset = _asset(
        "psa_trip",
        default_inputs={"query": "上海亲子两日游安排", "trip_dates": "下周末"},
        last_successful_inputs={
            "query": "上海亲子两日游安排",
            "city": "上海",
            "trip_dates": "下周末",
        },
    )

    monkeypatch.setattr(
        chat_module,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[asset]),
    )
    runtime = _runtime(tmp_path)

    first = asyncio.run(
        runtime.run(
            "以后每天早上 8 点帮我更新一下这个上海出行安排，trip_dates: 2026-05-09 到 2026-05-10"
        )
    )

    assert first["metadata"]["pending_state"] == "trigger_confirmation"
    assert (
        first["metadata"]["proposed_trigger"]["input_values"]["trip_dates"]
        == "2026-05-09 到 2026-05-10"
    )
    assert first["metadata"]["proposed_trigger"]["input_values"]["query"] == "上海亲子两日游安排"


def test_chat_trigger_creation_explicit_query_override_only_with_key_value(tmp_path, monkeypatch):
    asset = _asset(
        "psa_trip",
        default_inputs={"query": "上海亲子两日游安排"},
        last_successful_inputs={"query": "上海亲子两日游安排", "city": "上海"},
    )

    monkeypatch.setattr(
        chat_module,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[asset]),
    )
    runtime = _runtime(tmp_path)

    control_only = asyncio.run(runtime.run("每天早上 8 点更新，顺便考虑交通"))
    assert control_only["metadata"]["proposed_trigger"]["input_values"]["query"] == "上海亲子两日游安排"

    explicit = asyncio.run(
        runtime.run(
            "每天早上 8 点更新这个能力，query: 天津亲子两日游安排",
            session_id="new_trigger_session",
        )
    )
    assert explicit["metadata"]["proposed_trigger"]["input_values"]["query"] == "天津亲子两日游安排"


def test_chat_trigger_creation_asks_when_asset_ambiguous(tmp_path, monkeypatch):
    monkeypatch.setattr(
        chat_module,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[_asset("psa_a"), _asset("psa_b")]),
    )
    runtime = _runtime(tmp_path)

    result = asyncio.run(runtime.run("明天早上 8 点执行这个能力"))

    assert result["status"] == "waiting_input"
    assert result["metadata"]["pending_state"] == "trigger_clarification"
    assert "要运行的个人空间能力" in result["metadata"]["missing"]


def test_chat_trigger_clarification_missing_time_continues_to_confirmation(tmp_path, monkeypatch):
    create_calls = []
    asset = _asset("psa_weather")

    monkeypatch.setattr(
        chat_module,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[asset]),
    )
    monkeypatch.setattr(
        chat_module,
        "create_task_trigger",
        lambda request: create_calls.append(request)
        or TaskTriggerResult(
            trigger=TaskTrigger(
                trigger_id="trg_weather",
                user_id="default_user",
                asset_id=request["asset_id"],
                trigger_type=TaskTriggerType(request["trigger_type"]),
                schedule=request["schedule"],
                timezone=request["timezone"],
                input_values=request["input_values"],
            )
        ),
    )
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("帮我定时运行这个上海天气能力"))
    assert first["status"] == "waiting_input"
    assert first["metadata"]["pending_state"] == "trigger_clarification"
    assert "时间或频率" in first["metadata"]["missing"]
    assert first["metadata"]["policy_evidence"]["policy_source"] == "deterministic_guardrail"
    assert first["metadata"]["policy_evidence"]["safety_blocks"][0]["code"] == (
        "missing_trigger_inputs"
    )
    assert runtime._pending_state(first["session_id"])["state_type"] == "trigger_clarification"

    second = asyncio.run(runtime.run("每天早上8点", session_id=first["session_id"]))
    assert second["status"] == "waiting_input"
    assert second["metadata"]["pending_state"] == "trigger_confirmation"
    assert create_calls == []

    confirmed = asyncio.run(runtime.run("确认", session_id=first["session_id"]))
    assert confirmed["status"] == "success"
    assert create_calls[0]["asset_id"] == "psa_weather"
    assert create_calls[0]["schedule"]["time_of_day"] == "08:00"


def test_chat_trigger_clarification_missing_asset_continues_to_confirmation(tmp_path, monkeypatch):
    create_calls = []
    monkeypatch.setattr(
        chat_module,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[_asset("psa_weather_a"), _asset("psa_weather_b")]),
    )
    monkeypatch.setattr(
        chat_module,
        "create_task_trigger",
        lambda request: create_calls.append(request)
        or TaskTriggerResult(
            trigger=TaskTrigger(
                trigger_id="trg_weather_a",
                user_id="default_user",
                asset_id=request["asset_id"],
                trigger_type=TaskTriggerType(request["trigger_type"]),
                schedule=request["schedule"],
            )
        ),
    )
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("明天早上 8 点执行这个能力"))
    assert first["metadata"]["pending_state"] == "trigger_clarification"
    assert "要运行的个人空间能力" in first["metadata"]["missing"]

    second = asyncio.run(runtime.run("使用 psa_weather_a", session_id=first["session_id"]))
    assert second["status"] == "waiting_input"
    assert second["metadata"]["pending_state"] == "trigger_confirmation"
    assert second["metadata"]["proposed_trigger"]["asset_id"] == "psa_weather_a"
    assert create_calls == []


def test_chat_trigger_clarification_stays_waiting_when_asset_still_ambiguous(tmp_path, monkeypatch):
    create_calls = []
    monkeypatch.setattr(
        chat_module,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[_asset("psa_weather_a"), _asset("psa_weather_b")]),
    )
    monkeypatch.setattr(chat_module, "create_task_trigger", lambda request: create_calls.append(request))
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("明天早上 8 点执行这个能力"))
    second = asyncio.run(runtime.run("就是这个天气能力", session_id=first["session_id"]))

    assert second["status"] == "waiting_input"
    assert second["metadata"]["pending_state"] == "trigger_clarification"
    assert "要运行的个人空间能力" in second["metadata"]["missing"]
    assert create_calls == []


def test_chat_trigger_pause_resume_requires_confirmation(tmp_path, monkeypatch):
    calls = []
    trigger = TaskTrigger(
        trigger_id="trg_weather",
        user_id="default_user",
        asset_id="psa_weather",
        trigger_type=TaskTriggerType.DAILY,
        schedule={"time_of_day": "08:00"},
        status=TaskTriggerStatus.ACTIVE,
    )

    monkeypatch.setattr(
        chat_module,
        "list_task_triggers",
        lambda user_id: TaskTriggerListResult(items=[trigger]),
    )
    monkeypatch.setattr(
        chat_module,
        "pause_task_trigger",
        lambda trigger_id, user_id: calls.append(("pause", trigger_id, user_id))
        or TaskTriggerResult(trigger=trigger.model_copy(update={"status": TaskTriggerStatus.PAUSED})),
    )
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("暂停这个定时任务"))
    assert first["metadata"]["pending_state"] == "trigger_confirmation"
    assert calls == []

    confirmed = asyncio.run(runtime.run("确认", session_id=first["session_id"]))
    assert confirmed["status"] == "success"
    assert calls == [("pause", "trg_weather", "default_user")]


def test_chat_trigger_control_clarification_continues_to_confirmation(tmp_path, monkeypatch):
    calls = []
    trigger_a = TaskTrigger(
        trigger_id="trg_weather_a",
        user_id="default_user",
        asset_id="psa_weather_a",
        trigger_type=TaskTriggerType.DAILY,
        schedule={"time_of_day": "08:00"},
        status=TaskTriggerStatus.ACTIVE,
    )
    trigger_b = TaskTrigger(
        trigger_id="trg_weather_b",
        user_id="default_user",
        asset_id="psa_weather_b",
        trigger_type=TaskTriggerType.DAILY,
        schedule={"time_of_day": "09:00"},
        status=TaskTriggerStatus.ACTIVE,
    )

    monkeypatch.setattr(
        chat_module,
        "list_task_triggers",
        lambda user_id: TaskTriggerListResult(items=[trigger_a, trigger_b]),
    )
    monkeypatch.setattr(
        chat_module,
        "pause_task_trigger",
        lambda trigger_id, user_id: calls.append(("pause", trigger_id, user_id))
        or TaskTriggerResult(trigger=trigger_a.model_copy(update={"status": TaskTriggerStatus.PAUSED})),
    )
    runtime = _runtime(tmp_path)

    first = asyncio.run(runtime.run("暂停这个定时任务"))
    assert first["metadata"]["pending_state"] == "trigger_clarification"
    assert first["metadata"]["missing"] == ["target_trigger"]

    second = asyncio.run(runtime.run("trg_weather_a", session_id=first["session_id"]))
    assert second["status"] == "waiting_input"
    assert second["metadata"]["pending_state"] == "trigger_confirmation"
    assert calls == []

    confirmed = asyncio.run(runtime.run("确认", session_id=first["session_id"]))
    assert confirmed["status"] == "success"
    assert calls == [("pause", "trg_weather_a", "default_user")]


def test_stream_trigger_confirmation_does_not_bypass_confirmation(tmp_path, monkeypatch):
    create_calls = []
    monkeypatch.setattr(
        chat_module,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[_asset("psa_weather")]),
    )
    monkeypatch.setattr(
        chat_module,
        "create_task_trigger",
        lambda request: create_calls.append(request)
        or TaskTriggerResult(
            trigger=TaskTrigger(
                trigger_id="trg_weather",
                user_id="default_user",
                asset_id=request["asset_id"],
                trigger_type=TaskTriggerType(request["trigger_type"]),
                schedule=request["schedule"],
            )
        ),
    )
    runtime = _runtime(tmp_path)

    events = _collect_stream_events(
        asyncio.run(runtime.stream("每天早上 8 点帮我运行这个上海天气能力"))
    )

    assert events[-1]["type"] == "requires_input"
    assert events[-1]["metadata"]["pending_state"] == "trigger_confirmation"
    assert create_calls == []


def test_stream_trigger_clarification_continues_without_bypassing_confirmation(tmp_path, monkeypatch):
    create_calls = []
    monkeypatch.setattr(
        chat_module,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[_asset("psa_weather")]),
    )
    monkeypatch.setattr(
        chat_module,
        "create_task_trigger",
        lambda request: create_calls.append(request)
        or TaskTriggerResult(
            trigger=TaskTrigger(
                trigger_id="trg_weather",
                user_id="default_user",
                asset_id=request["asset_id"],
                trigger_type=TaskTriggerType(request["trigger_type"]),
                schedule=request["schedule"],
            )
        ),
    )
    runtime = _runtime(tmp_path)

    first_events = _collect_stream_events(
        asyncio.run(runtime.stream("帮我定时运行这个上海天气能力"))
    )
    session_id = first_events[-1]["session_id"]
    assert first_events[-1]["type"] == "requires_input"
    assert first_events[-1]["metadata"]["pending_state"] == "trigger_clarification"

    second_events = _collect_stream_events(
        asyncio.run(runtime.stream("每天早上8点", session_id=session_id))
    )
    assert second_events[-1]["type"] == "requires_input"
    assert second_events[-1]["metadata"]["pending_state"] == "trigger_confirmation"
    assert create_calls == []


def test_first_level_mapper_removes_default_city_and_passes_timeout(tmp_path):
    runtime = _runtime(tmp_path)
    manifest = {
        "skill_id": "skills/default/meituan-travel",
        "name": "meituan-travel",
        "input_schema": {
            "query": {"type": "string"},
            "city": {"type": "string"},
        },
        "execution_policy": {"timeout_seconds": 300.0},
    }

    async def fake_normalize_arguments(context, fallback_inputs):
        assert "city" in context.tool_context["allowed_fields"]
        return ToolArgumentPolicyDecision(
            normalized_inputs={
                "query": fallback_inputs["query"],
                "city": "天津",
            },
            provider_config={"city": "天津"},
            confidence=0.9,
            source=PolicySource.LLM_AGENT,
        )

    from modules.orchestration.api import chat_service as chat_module

    original = chat_module.policy_service.normalize_arguments
    chat_module.policy_service.normalize_arguments = fake_normalize_arguments
    try:
        normalized, evidence = asyncio.run(
            runtime._normalize_first_level_inputs(
                prompt="我5月2日到5月3日想带孩子去天津玩两天，帮我安排住宿、吃饭和景点。",
                fallback_inputs={"query": "我5月2日到5月3日想带孩子去天津玩两天，帮我安排住宿、吃饭和景点。"},
                manifest=manifest,
            )
        )
    finally:
        chat_module.policy_service.normalize_arguments = original

    assert normalized["city"] == "天津"
    assert normalized["adapter_config"]["city"] == "天津"
    assert normalized["adapter_config"]["timeout"] == 300.0
    assert "北京" not in str(normalized)
    assert evidence["execution_timeout"]["timeout_seconds"] == 300.0
    assert evidence["execution_timeout"]["source"] == "skill_manifest_execution_policy"
