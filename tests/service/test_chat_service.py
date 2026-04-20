from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager

from modules.audit_trace.store import WorkflowStore
from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.api.chat_service import ChatAgentRuntime
from modules.orchestration.run.engine import RunEngine
from shared.schemas.runtime_messages import AgentState


class _FakeToolFunction:
    def __init__(self, name: str) -> None:
        self.name = name


class _FakeToolCall:
    def __init__(self, name: str) -> None:
        self.function = _FakeToolFunction(name)


class _FakeMemory:
    def clear(self) -> None:
        return None

    def add_message(self, _message) -> None:
        return None


class _FakeAgent:
    name = "fake-agent"
    max_steps = 3

    def __init__(self) -> None:
        self.state = AgentState.IDLE
        self.current_step = 0
        self.memory = _FakeMemory()
        self.final_answer = ""
        self.current_thought = ""
        self.last_tool_result = None
        self.tool_calls = []
        self.messages = []
        self._thought_index = 0

    def update_memory(self, _role: str, _content: str) -> None:
        return None

    @asynccontextmanager
    async def state_context(self, state: AgentState):
        previous = self.state
        self.state = state
        try:
            yield
        finally:
            if self.state != AgentState.FINISHED:
                self.state = previous

    async def think(self) -> bool:
        self._thought_index += 1
        if self._thought_index == 1:
            self.current_thought = "先确定需要调用什么工具。"
            self.tool_calls = [_FakeToolCall("demo_tool")]
            return True
        self.current_thought = "整理最终答案。"
        self.tool_calls = []
        self.final_answer = "这是最终答案。"
        self.state = AgentState.FINISHED
        return False

    async def act(self) -> str:
        return "Observed output of cmd `demo_tool` executed:\n内部执行结果"

    def is_stuck(self) -> bool:
        return False

    def handle_stuck_state(self) -> None:
        return None

    async def cleanup(self) -> None:
        return None


async def _collect_stream_chunks(response) -> list[str]:
    chunks = []
    async for chunk in response.body_iterator:
        chunks.append(chunk.decode() if isinstance(chunk, bytes) else chunk)
    return chunks


def test_chat_stream_separates_status_from_final_answer(tmp_path):
    async def _run_test():
        store = WorkflowStore(tmp_path / "chat-service.db")
        runtime = ChatAgentRuntime(
            run_engine=RunEngine(RunStore(tmp_path / "runs.db")),
            store=store,
            agent_factory=lambda: asyncio.sleep(0, result=_FakeAgent()),
        )

        response = await runtime.stream("帮我执行一个长任务")
        payload = "".join(await _collect_stream_chunks(response))
        events = [
            json.loads(line[6:])
            for line in payload.splitlines()
            if line.startswith("data: ")
        ]

        event_types = [event["type"] for event in events]
        assert "thinking" in event_types
        assert "status" in event_types
        assert "response" not in event_types

        final_event = events[-1]
        assert final_event["type"] == "complete"
        assert final_event["content"] == "这是最终答案。"

        messages = store.get_chat_messages(final_event["session_id"])
        assistant_message = messages[-1]
        assert assistant_message["content"] == "这是最终答案。"
        assert assistant_message["metadata"]["thinking"] == [
            "先确定需要调用什么工具。",
            "整理最终答案。",
        ]
        assert assistant_message["metadata"]["execution"][0]["status"].startswith(
            "正在执行第 1 步：调用 demo_tool"
        )

        sessions = store.get_chat_sessions()
        assert sessions[0]["status"] == "active"
        linked_run = runtime._run_engine.get_run(final_event["session_id"])
        assert linked_run is not None
        assert linked_run.goal == "帮我执行一个长任务"
        assert linked_run.entry_type == "chat"

    asyncio.run(_run_test())
