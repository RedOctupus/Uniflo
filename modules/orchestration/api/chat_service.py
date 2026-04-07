from __future__ import annotations

import asyncio
import datetime as dt
import json
from contextlib import asynccontextmanager
from typing import AsyncIterator, Awaitable, Callable, Optional

from fastapi.responses import StreamingResponse

from modules.audit_trace.store import workflow_store
from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.agents.uniflo import UniFlo
from modules.orchestration.run.engine import RunEngine
from shared.schemas.runtime_messages import AgentState, Message


def _utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


class ChatAgentRuntime:
    """
    Manage a long-lived UniFlo instance for chat-style orchestration endpoints.

    The workflow API remains the primary backend surface. This runtime is an
    additive capability extracted from the older branch so callers can exercise
    the agent/tool mainline without replacing the workflow task protocol.
    """

    def __init__(
        self,
        run_engine: RunEngine,
        *,
        store=workflow_store,
        agent_factory: Optional[Callable[[], Awaitable[UniFlo]]] = None,
    ) -> None:
        self._agent: Optional[UniFlo] = None
        self._lock = asyncio.Lock()
        self.last_error: str = ""
        self._store = store
        self._run_engine = run_engine
        self._agent_factory = agent_factory or UniFlo.create

    @property
    def agent(self) -> Optional[UniFlo]:
        return self._agent

    @property
    def is_ready(self) -> bool:
        return self._agent is not None

    async def start(self) -> None:
        # Warm the runtime during service startup so `/api/health` and
        # `/api/status` reflect the real chat availability of the current
        # environment instead of a permanently lazy "not initialized" state.
        async with self._lock:
            try:
                await self._reset_agent()
            except RuntimeError:
                # Keep the main workflow API available even if chat runtime
                # cannot initialize in the current environment.
                return None

    async def stop(self) -> None:
        if self._agent is not None:
            await self._agent.cleanup()
            self._agent = None
        self.last_error = ""

    async def _reset_agent(self) -> UniFlo:
        if self._agent is None:
            try:
                self._agent = await self._agent_factory()
                self.last_error = ""
            except Exception as exc:  # pragma: no cover - environment dependent
                self.last_error = str(exc)
                raise RuntimeError(
                    "Chat agent is unavailable until optional runtime dependencies "
                    "and LLM settings are configured correctly."
                ) from exc
        assert self._agent is not None
        self._agent.state = AgentState.IDLE
        self._agent.current_step = 0
        self._agent.memory.clear()
        return self._agent

    def _ensure_session(self, session_id: Optional[str]) -> str:
        return self._store.create_chat_session(session_id)

    def _restore_session(self, agent: UniFlo, session_id: str) -> None:
        messages = self._store.get_chat_messages(session_id)
        agent.memory.clear()
        for item in messages:
            role = item.get("role")
            content = item.get("content") or ""
            if role == "user":
                agent.memory.add_message(Message.user_message(content))
            elif role == "assistant":
                agent.memory.add_message(Message.assistant_message(content))

    @asynccontextmanager
    async def _prepare_agent(self, session_id: Optional[str]):
        agent = await self._reset_agent()
        resolved_session_id = self._ensure_session(session_id)
        self._restore_session(agent, resolved_session_id)
        self._store.update_chat_session(
            resolved_session_id,
            status="running",
            metadata={"agent": agent.name},
        )
        try:
            yield agent, resolved_session_id
        except Exception as exc:
            self.last_error = str(exc)
            self._store.update_chat_session(
                resolved_session_id,
                status="error",
                metadata={"agent": agent.name},
                error=str(exc),
            )
            raise

    async def run(self, prompt: str, session_id: Optional[str] = None) -> dict:
        # P1-D: Create or advance Run
        # --- Phase 1 Compatibility Strategy ---
        # Currently, chat requests create or advance a `Run`, but we reuse `run_id` as `session_id`.
        # This is a temporary implicit coupling to avoid breaking the frontend during Phase 1.
        # In subsequent phases, `session_id` and `run_id` will be explicitly separated.
        if not session_id:
            run = self._run_engine.create_run(entry_type="chat", goal=prompt)
            session_id = run.run_id
        else:
            try:
                run = self._run_engine.advance_run(session_id)
            except ValueError:
                pass
        async with self._lock:
            async with self._prepare_agent(session_id) as (agent, resolved_session_id):
                initial_msg_count = len(agent.messages)
                agent.update_memory("user", prompt)
                self._store.append_chat_message(
                    resolved_session_id,
                    role="user",
                    content=prompt,
                    status="completed",
                )
                content = "No steps executed"
                step_count = 0
                async with agent.state_context(AgentState.RUNNING):
                    while (
                        step_count < agent.max_steps
                        and agent.state != AgentState.FINISHED
                    ):
                        step_count += 1
                        step_result = await agent.step()
                        content = step_result
                        if agent.is_stuck():
                            agent.handle_stuck_state()
                        final_content = self._extract_final_response(agent)
                        if final_content is not None:
                            content = final_content
                            break
                    else:
                        if step_count >= agent.max_steps:
                            agent.current_step = 0
                            agent.state = AgentState.IDLE
                            content = (
                                f"Terminated: Reached max steps ({agent.max_steps})"
                            )
                        else:
                            content = None
                            new_messages = agent.messages[initial_msg_count:]
                            for msg in reversed(new_messages):
                                if msg.role == "assistant" and msg.content:
                                    content = msg.content
                                    break
                            if not content:
                                for msg in reversed(new_messages):
                                    if msg.role == "tool" and msg.name != "terminate" and msg.content:
                                        content = f"执行完成。最近操作结果：\n```text\n{msg.content}\n```"
                                        break
                            if not content:
                                content = "执行完毕，但未能生成有效的最终答案文本。"
                self._store.append_chat_message(
                    resolved_session_id,
                    role="assistant",
                    content=content,
                    status="completed",
                    metadata={"steps": step_count, "agent": agent.name},
                )
                self._store.update_chat_session(
                    resolved_session_id,
                    status="active",
                    metadata={"agent": agent.name, "steps": step_count},
                )
            self.last_error = ""
            return {
                "content": content,
                "status": "success",
                "session_id": resolved_session_id,
                "run_id": session_id,
                "metadata": {
                    "steps": step_count,
                    "agent": agent.name,
                    "timestamp": _utc_now(),
                },
            }

    async def stream(
        self, prompt: str, session_id: Optional[str] = None
    ) -> StreamingResponse:
        # P1-D: Create or advance Run
        # --- Phase 1 Compatibility Strategy ---
        # Same as `run()`, we temporarily reuse `run_id` as `session_id` to maintain Phase 1 boundaries.
        if not session_id:
            run = self._run_engine.create_run(entry_type="chat", goal=prompt)
            session_id = run.run_id
        else:
            try:
                run = self._run_engine.advance_run(session_id)
            except ValueError:
                pass

        async def event_stream() -> AsyncIterator[str]:
            async with self._lock:
                async with self._prepare_agent(session_id) as (
                    agent,
                    resolved_session_id,
                ):
                    initial_msg_count = len(agent.messages)
                    self._store.append_chat_message(
                        resolved_session_id,
                        role="user",
                        content=prompt,
                        status="completed",
                    )
                    final_content = ""
                    step_count = 0
                    start = {
                        "type": "start",
                        "content": f"Start processing: {prompt[:80]}",
                        "session_id": resolved_session_id,
                        "timestamp": _utc_now(),
                    }
                    yield f"data: {json.dumps(start, ensure_ascii=False)}\n\n"

                    agent.update_memory("user", prompt)
                    max_steps = getattr(agent, "max_steps", 20)
                    try:
                        async with agent.state_context(AgentState.RUNNING):
                            while (
                                step_count < max_steps
                                and agent.state != AgentState.FINISHED
                            ):
                                step_count += 1
                                step_event = {
                                    "type": "thinking",
                                    "content": f"Executing step {step_count}/{max_steps}...",
                                    "step": step_count,
                                    "session_id": resolved_session_id,
                                    "timestamp": _utc_now(),
                                }
                                yield f"data: {json.dumps(step_event, ensure_ascii=False)}\n\n"

                                step_result = await agent.step()
                                
                                # Send tool calls as thinking if any
                                if hasattr(agent, "tool_calls") and agent.tool_calls:
                                    tool_names = [call.function.name for call in agent.tool_calls]
                                    if tool_names:
                                        tools_str = ", ".join(tool_names)
                                        thinking_event = {
                                            "type": "thinking",
                                            "content": f"Executing tools: {tools_str}",
                                            "step": step_count,
                                            "session_id": resolved_session_id,
                                            "timestamp": _utc_now(),
                                        }
                                        yield f"data: {json.dumps(thinking_event, ensure_ascii=False)}\n\n"

                                if agent.is_stuck():
                                    agent.handle_stuck_state()

                                final_content = self._extract_final_response(agent)
                                if final_content is not None:
                                    done = {
                                        "type": "complete",
                                        "content": final_content,
                                        "step": step_count,
                                        "session_id": resolved_session_id,
                                        "timestamp": _utc_now(),
                                    }
                                    self._store.append_chat_message(
                                        resolved_session_id,
                                        role="assistant",
                                        content=final_content,
                                        status="completed",
                                        metadata={
                                            "steps": step_count,
                                            "agent": agent.name,
                                        },
                                    )
                                    self._store.update_chat_session(
                                        resolved_session_id,
                                        status="active",
                                        metadata={
                                            "agent": agent.name,
                                            "steps": step_count,
                                        },
                                    )
                                    yield f"data: {json.dumps(done, ensure_ascii=False)}\n\n"
                                    break
                            else:
                                if step_count >= agent.max_steps:
                                    agent.current_step = 0
                                    agent.state = AgentState.IDLE
                                    final_content = f"Terminated: Reached max steps ({agent.max_steps})"
                                else:
                                    final_content = None
                                    new_messages = agent.messages[initial_msg_count:]
                                    for msg in reversed(new_messages):
                                        if msg.role == "assistant" and msg.content:
                                            final_content = msg.content
                                            break
                                    if not final_content:
                                        for msg in reversed(new_messages):
                                            if msg.role == "tool" and msg.name != "terminate" and msg.content:
                                                final_content = f"执行完成。最近操作结果：\n```text\n{msg.content}\n```"
                                                break
                                    if not final_content:
                                        final_content = "执行完毕，但未能生成有效的最终答案文本。"
                                self._store.append_chat_message(
                                    resolved_session_id,
                                    role="assistant",
                                    content=final_content,
                                    status="completed",
                                    metadata={"steps": step_count, "agent": agent.name},
                                )
                                self._store.update_chat_session(
                                    resolved_session_id,
                                    status="active",
                                    metadata={"agent": agent.name, "steps": step_count},
                                )
                                done = {
                                    "type": "complete",
                                    "content": final_content,
                                    "step": step_count,
                                    "session_id": resolved_session_id,
                                    "timestamp": _utc_now(),
                                }
                                yield f"data: {json.dumps(done, ensure_ascii=False)}\n\n"
                    except Exception as exc:
                        self.last_error = str(exc)
                        agent.state = AgentState.IDLE
                        self._store.append_chat_message(
                            resolved_session_id,
                            role="assistant",
                            content=f"Processing failed: {str(exc)}",
                            status="error",
                            metadata={"steps": step_count, "agent": agent.name},
                        )
                        error_event = {
                            "type": "error",
                            "content": f"Processing failed: {str(exc)}",
                            "step": step_count,
                            "session_id": resolved_session_id,
                            "timestamp": _utc_now(),
                        }
                        yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"
                    else:
                        self.last_error = ""

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @staticmethod
    def _extract_final_response(agent: UniFlo) -> Optional[str]:
        if getattr(agent, "tool_calls", None):
            return None
        if not agent.messages:
            return None
        last_message = agent.messages[-1]
        if last_message.role != "assistant":
            return None
        content = last_message.content or ""
        return content.strip() or None


__all__ = ["ChatAgentRuntime"]
