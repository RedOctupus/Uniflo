from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager

from modules.audit_trace.store import WorkflowStore
from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.api import chat_service as chat_module
from modules.orchestration.api.chat_service import ChatAgentRuntime
from modules.orchestration.run.engine import RunEngine
from shared.schemas.natural_language_routing import (
    NaturalLanguageNextAction,
    NaturalLanguageRouteResult,
    NaturalLanguageRouteStatus,
    NaturalLanguageRouteType,
    SecondLevelCandidateSource,
    SecondLevelRouteCandidate,
)
from shared.schemas.runtime_messages import AgentState
from shared.schemas.second_level_skill import SecondLevelSkillExecutionResult
from shared.schemas.skill_acquisition import (
    PendingDependencyPlan,
    PendingRemoteCandidate,
    SkillAcquisitionResult,
    SkillAcquisitionStatus,
)
from shared.schemas.skill_manifest import SkillManifest
from shared.schemas.skill_source import SkillSourceType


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
    assert final["status"] == "success"
    assert calls[0]["second_level_skill_id"] == "sls_weather"
    assert calls[0]["inputs"]["destination"] == "上海"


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
    assert final["metadata"]["execution"]["second_level_skill_id"] == "sls_weather"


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
    runtime = _runtime(tmp_path)

    result = asyncio.run(runtime.run("帮我看看天气"))

    assert result["status"] == "success"
    assert calls[0]["query"] == "天气能力"
    assert result["metadata"]["acquisition"]["status"] == "local_hit"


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
