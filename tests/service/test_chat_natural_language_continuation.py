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
