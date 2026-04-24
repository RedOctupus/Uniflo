from __future__ import annotations

import asyncio
import datetime as dt
import inspect
import json
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Awaitable, Callable, Optional

from fastapi.responses import StreamingResponse

from modules.audit_trace.store import workflow_store
from modules.orchestration.agents.uniflo import UniFlo
from modules.orchestration.run.engine import RunEngine
from modules.skill_lifecycle.public_api import route_natural_language_interaction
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
        if hasattr(self._agent, "final_answer"):
            self._agent.final_answer = ""
        if hasattr(self._agent, "current_thought"):
            self._agent.current_thought = ""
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

    def _touch_running_session(
        self,
        session_id: str,
        *,
        agent_name: str,
        step_count: int,
    ) -> None:
        self._store.update_chat_session(
            session_id,
            status="running",
            metadata={"agent": agent_name, "steps": step_count},
        )

    def _mark_session_active(
        self,
        session_id: str,
        *,
        agent_name: str,
        step_count: int,
    ) -> None:
        self._store.update_chat_session(
            session_id,
            status="active",
            metadata={"agent": agent_name, "steps": step_count},
        )

    def _record_assistant_message(
        self,
        session_id: str,
        *,
        content: str,
        status: str,
        step_count: int,
        agent_name: str,
        thinking: Optional[list[str]] = None,
        execution: Optional[list[dict[str, Any]]] = None,
    ) -> None:
        self._store.append_chat_message(
            session_id,
            role="assistant",
            content=content,
            status=status,
            metadata={
                "steps": step_count,
                "agent": agent_name,
                "thinking": thinking or [],
                "execution": execution or [],
            },
        )

    @staticmethod
    def _build_execution_status(
        agent: UniFlo, step_count: int
    ) -> Optional[dict[str, Any]]:
        tool_calls = getattr(agent, "tool_calls", None) or []
        tool_names = [call.function.name for call in tool_calls if call.function.name]
        if not tool_names:
            return None
        label = "、".join(tool_names)
        return {
            "type": "status",
            "content": f"正在执行第 {step_count} 步：调用 {label}",
            "step": step_count,
            "tool": tool_names[0],
            "tools": tool_names,
            "timestamp": _utc_now(),
        }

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
        route_result = await route_natural_language_interaction(
            {
                "user_input": prompt,
                "user_id": "default_user",
                "source_run_id": session_id,
            }
        )
        if getattr(route_result, "route_type", None) != "chat_only":
            resolved_session_id = self._ensure_session(session_id)
            self._store.append_chat_message(
                resolved_session_id,
                role="user",
                content=prompt,
                status="completed",
            )
            content = json.dumps(route_result.model_dump(mode="json"), ensure_ascii=False)
            status = (
                "failed"
                if getattr(route_result, "status", "") == "failed"
                else "success"
            )
            self._record_assistant_message(
                resolved_session_id,
                content=content,
                status=status,
                step_count=1,
                agent_name="P2-6A-router",
                execution=[
                    {
                        "step": 1,
                        "status": "P2-6A natural-language route completed",
                        "tools": ["natural_language_interaction_route"],
                    }
                ],
            )
            self._mark_session_active(
                resolved_session_id,
                agent_name="P2-6A-router",
                step_count=1,
            )
            self.last_error = ""
            return {
                "content": content,
                "status": status,
                "session_id": resolved_session_id,
                "run_id": session_id,
                "metadata": {
                    "steps": 1,
                    "agent": "P2-6A-router",
                    "timestamp": _utc_now(),
                    "route_type": getattr(
                        getattr(route_result, "route_type", None), "value", None
                    ),
                    "next_action": getattr(
                        getattr(route_result, "next_action", None), "value", None
                    ),
                },
            }
        async with self._lock:
            async with self._prepare_agent(session_id) as (agent, resolved_session_id):
                agent.update_memory("user", prompt)
                self._store.append_chat_message(
                    resolved_session_id,
                    role="user",
                    content=prompt,
                    status="completed",
                )
                content = "No steps executed"
                step_count = 0
                thinking_log: list[str] = []
                execution_log: list[dict[str, Any]] = []
                if self._uses_legacy_step_protocol(agent):
                    step_count = 1
                    self._touch_running_session(
                        resolved_session_id,
                        agent_name=agent.name,
                        step_count=step_count,
                    )
                    step_result = agent.step()
                    content = (
                        await step_result
                        if inspect.isawaitable(step_result)
                        else str(step_result)
                    )
                    self._record_assistant_message(
                        resolved_session_id,
                        content=content,
                        status="completed",
                        step_count=step_count,
                        agent_name=agent.name,
                    )
                    self._mark_session_active(
                        resolved_session_id,
                        agent_name=agent.name,
                        step_count=step_count,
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
                async with agent.state_context(AgentState.RUNNING):
                    while (
                        step_count < agent.max_steps
                        and agent.state != AgentState.FINISHED
                    ):
                        step_count += 1
                        self._touch_running_session(
                            resolved_session_id,
                            agent_name=agent.name,
                            step_count=step_count,
                        )

                        should_act = await agent.think()
                        if agent.current_thought.strip():
                            thinking_log.append(agent.current_thought.strip())

                        if should_act:
                            status_event = self._build_execution_status(
                                agent, step_count
                            )
                            if status_event is not None:
                                execution_log.append(
                                    {
                                        "step": step_count,
                                        "status": status_event["content"],
                                        "tools": status_event.get("tools", []),
                                    }
                                )
                            step_result = await agent.act()

                            if agent.last_tool_result:
                                tool_res = agent.last_tool_result
                                if (
                                    getattr(tool_res, "requires_input", False)
                                    or getattr(tool_res, "status") == "waiting_input"
                                ):
                                    self._store.update_chat_session(
                                        resolved_session_id,
                                        status="waiting_input",
                                        metadata={
                                            "agent": agent.name,
                                            "steps": step_count,
                                        },
                                    )
                                    agent.state = AgentState.IDLE
                                    content = (
                                        getattr(tool_res, "user_visible_result", None)
                                        or "需要补充信息"
                                    )
                                    self._record_assistant_message(
                                        resolved_session_id,
                                        content=content,
                                        status="waiting_input",
                                        step_count=step_count,
                                        agent_name=agent.name,
                                        thinking=thinking_log,
                                        execution=execution_log,
                                    )
                                    return {
                                        "content": content,
                                        "status": "waiting_input",
                                        "session_id": resolved_session_id,
                                        "run_id": session_id,
                                        "requires_input": True,
                                        "metadata": {
                                            "steps": step_count,
                                            "agent": agent.name,
                                            "timestamp": _utc_now(),
                                        },
                                    }
                                elif (
                                    getattr(tool_res, "degraded", False)
                                    or getattr(tool_res, "status") == "degraded"
                                ):
                                    self._store.update_chat_session(
                                        resolved_session_id,
                                        status="degraded",
                                        metadata={
                                            "agent": agent.name,
                                            "steps": step_count,
                                        },
                                    )
                        else:
                            execution_log.append(
                                {
                                    "step": step_count,
                                    "status": f"正在执行第 {step_count} 步：整理最终答案",
                                    "tools": [],
                                }
                            )
                            step_result = "Thinking complete - no action needed"

                        content = step_result
                        if agent.is_stuck():
                            agent.handle_stuck_state()
                        final_content = self._extract_final_response(agent)
                        if final_content is not None:
                            content = final_content
                            break
                    else:
                        agent.current_step = 0
                        agent.state = AgentState.IDLE
                        # Try to extract fallback result even on max steps
                        fallback = self._extract_fallback_result(agent)
                        content = (
                            fallback
                            if fallback
                            else f"Terminated: Reached max steps ({agent.max_steps})"
                        )
                self._record_assistant_message(
                    resolved_session_id,
                    content=content,
                    status="completed",
                    step_count=step_count,
                    agent_name=agent.name,
                    thinking=thinking_log,
                    execution=execution_log,
                )
                self._mark_session_active(
                    resolved_session_id,
                    agent_name=agent.name,
                    step_count=step_count,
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

    @staticmethod
    def _uses_legacy_step_protocol(agent: UniFlo) -> bool:
        instance_attrs = getattr(agent, "__dict__", {})
        return (
            "step" in instance_attrs
            and "think" not in instance_attrs
            and "act" not in instance_attrs
        )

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
                    self._store.append_chat_message(
                        resolved_session_id,
                        role="user",
                        content=prompt,
                        status="completed",
                    )
                    final_content = ""
                    step_count = 0
                    thinking_log: list[str] = []
                    execution_log: list[dict[str, Any]] = []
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
                                self._touch_running_session(
                                    resolved_session_id,
                                    agent_name=agent.name,
                                    step_count=step_count,
                                )

                                should_act = await agent.think()

                                thought = agent.current_thought

                                if thought.strip():
                                    thinking_log.append(thought.strip())
                                    thinking_event = {
                                        "type": "thinking",
                                        "content": thought.strip(),
                                        "step": step_count,
                                        "session_id": resolved_session_id,
                                        "timestamp": _utc_now(),
                                    }
                                    yield f"data: {json.dumps(thinking_event, ensure_ascii=False)}\n\n"

                                if should_act:
                                    status_event = self._build_execution_status(
                                        agent, step_count
                                    )
                                    if status_event is not None:
                                        status_event["session_id"] = resolved_session_id
                                        execution_log.append(
                                            {
                                                "step": step_count,
                                                "status": status_event["content"],
                                                "tools": status_event.get("tools", []),
                                            }
                                        )
                                        yield f"data: {json.dumps(status_event, ensure_ascii=False)}\n\n"
                                    step_result = await agent.act()

                                    if agent.last_tool_result:
                                        tool_res = agent.last_tool_result
                                        if (
                                            getattr(tool_res, "requires_input", False)
                                            or getattr(tool_res, "status")
                                            == "waiting_input"
                                        ):
                                            content_val = (
                                                getattr(
                                                    tool_res,
                                                    "user_visible_result",
                                                    None,
                                                )
                                                or "需要补充信息"
                                            )
                                            req_input_event = {
                                                "type": "requires_input",
                                                "content": content_val,
                                                "step": step_count,
                                                "session_id": resolved_session_id,
                                                "timestamp": _utc_now(),
                                            }
                                            self._store.update_chat_session(
                                                resolved_session_id,
                                                status="waiting_input",
                                                metadata={
                                                    "agent": agent.name,
                                                    "steps": step_count,
                                                },
                                            )
                                            yield f"data: {json.dumps(req_input_event, ensure_ascii=False)}\n\n"

                                            agent.state = AgentState.IDLE
                                            final_content = content_val
                                            self._record_assistant_message(
                                                resolved_session_id,
                                                content=final_content,
                                                status="waiting_input",
                                                step_count=step_count,
                                                agent_name=agent.name,
                                                thinking=thinking_log,
                                                execution=execution_log,
                                            )
                                            break
                                        elif getattr(tool_res, "status") == "failed":
                                            error_val = (
                                                getattr(tool_res, "error_summary", None)
                                                or "执行失败"
                                            )
                                            # Could optionally emit an error event and break, but let agent decide to retry
                                            pass
                                        elif (
                                            getattr(tool_res, "degraded", False)
                                            or getattr(tool_res, "status") == "degraded"
                                        ):
                                            degraded_val = (
                                                getattr(
                                                    tool_res,
                                                    "user_visible_result",
                                                    None,
                                                )
                                                or "部分服务降级"
                                            )
                                            degraded_event = {
                                                "type": "degraded",
                                                "content": degraded_val,
                                                "step": step_count,
                                                "session_id": resolved_session_id,
                                                "timestamp": _utc_now(),
                                            }
                                            yield f"data: {json.dumps(degraded_event, ensure_ascii=False)}\n\n"
                                            self._store.update_chat_session(
                                                resolved_session_id,
                                                status="degraded",
                                                metadata={
                                                    "agent": agent.name,
                                                    "steps": step_count,
                                                },
                                            )
                                else:
                                    status_event = {
                                        "type": "status",
                                        "content": f"正在执行第 {step_count} 步：整理最终答案",
                                        "step": step_count,
                                        "session_id": resolved_session_id,
                                        "timestamp": _utc_now(),
                                    }
                                    execution_log.append(
                                        {
                                            "step": step_count,
                                            "status": status_event["content"],
                                            "tools": [],
                                        }
                                    )
                                    yield f"data: {json.dumps(status_event, ensure_ascii=False)}\n\n"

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
                                    self._record_assistant_message(
                                        resolved_session_id,
                                        content=final_content,
                                        status="completed",
                                        step_count=step_count,
                                        agent_name=agent.name,
                                        thinking=thinking_log,
                                        execution=execution_log,
                                    )
                                    self._mark_session_active(
                                        resolved_session_id,
                                        agent_name=agent.name,
                                        step_count=step_count,
                                    )
                                    yield f"data: {json.dumps(done, ensure_ascii=False)}\n\n"
                                    break
                            else:
                                agent.current_step = 0
                                agent.state = AgentState.IDLE
                                fallback = self._extract_fallback_result(agent)
                                final_content = (
                                    fallback
                                    if fallback
                                    else f"Terminated: Reached max steps ({agent.max_steps})"
                                )
                                self._record_assistant_message(
                                    resolved_session_id,
                                    content=final_content,
                                    status="completed",
                                    step_count=step_count,
                                    agent_name=agent.name,
                                    thinking=thinking_log,
                                    execution=execution_log,
                                )
                                self._mark_session_active(
                                    resolved_session_id,
                                    agent_name=agent.name,
                                    step_count=step_count,
                                )
                                done = {
                                    "type": "complete",
                                    "content": final_content,
                                    "step": step_count,
                                    "session_id": resolved_session_id,
                                    "timestamp": _utc_now(),
                                }
                                yield f"data: {json.dumps(done, ensure_ascii=False)}\n\n"
                    except asyncio.CancelledError:
                        agent.state = AgentState.IDLE
                        self._mark_session_active(
                            resolved_session_id,
                            agent_name=agent.name,
                            step_count=step_count,
                        )
                        raise
                    except Exception as exc:
                        self.last_error = str(exc)
                        agent.state = AgentState.IDLE
                        self._record_assistant_message(
                            resolved_session_id,
                            content=f"Processing failed: {str(exc)}",
                            status="error",
                            step_count=step_count,
                            agent_name=agent.name,
                            thinking=thinking_log,
                            execution=execution_log,
                        )
                        self._store.update_chat_session(
                            resolved_session_id,
                            status="error",
                            metadata={"agent": agent.name, "steps": step_count},
                            error=str(exc),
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
    def _extract_fallback_result(agent: UniFlo) -> Optional[str]:
        if hasattr(agent, "last_tool_result") and agent.last_tool_result:
            result = agent.last_tool_result

            # Use error_summary if tool failed
            if hasattr(result, "success") and not getattr(result, "success", True):
                err_sum = getattr(result, "error_summary", None)
                if err_sum:
                    return f"任务执行失败: {err_sum}"

            # Use user_visible_result if tool succeeded
            uvr = getattr(result, "user_visible_result", None)
            if uvr:
                return str(uvr)

        return None

    @staticmethod
    def _extract_final_response(agent: UniFlo) -> Optional[str]:
        # Main formal path: agent explicitly provides final answer via special tool (like terminate)
        if hasattr(agent, "final_answer") and agent.final_answer.strip():
            return agent.final_answer.strip()

        # Only fallback if the agent has finished its work or reached max steps
        if agent.state == AgentState.FINISHED:
            fallback = ChatAgentRuntime._extract_fallback_result(agent)
            if fallback:
                return fallback
            return "任务已结束，但未生成可展示答案。"

        return None


__all__ = ["ChatAgentRuntime"]
