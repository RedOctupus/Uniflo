from __future__ import annotations

import asyncio
import datetime as dt
import inspect
import json
import re
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Awaitable, Callable, Optional

from fastapi.responses import StreamingResponse

from modules.audit_trace.store import workflow_store
from modules.orchestration.agents.uniflo import UniFlo
from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.run.engine import RunEngine
from modules.orchestration.skill_runtime.llm_agent_policy import policy_service
from modules.orchestration.skill_runtime.contract_schema import (
    apply_provider_mappings,
    required_path_groups,
    required_paths,
    schema_field_names,
)
from modules.orchestration.skill_runtime.resolvers import apply_resolvers
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
from modules.skill_lifecycle.public_api import (
    acquire_first_level_skill,
    auto_compose_second_level_skill,
    execute_second_level_skill,
    route_natural_language_interaction,
)
from modules.personal_space.public_api import (
    list_second_level_skill_assets,
    save_second_level_skill_asset,
)
from modules.task_triggers.public_api import (
    create_task_trigger,
    disable_task_trigger,
    list_task_triggers,
    pause_task_trigger,
    resume_task_trigger,
)
from shared.schemas.personal_space import PersonalAssetStatus
from shared.schemas.llm_agent_policy import (
    DialogPolicyDecision,
    PolicyContext,
    PolicyRisk,
    PolicySource,
    PolicyTask,
)
from shared.schemas.natural_language_routing import (
    CandidatePresentationSummary,
    ConstraintMatchDecision,
    DialogIntentDecision,
    DialogIntentType,
    NaturalLanguagePendingState,
    NaturalLanguagePendingStateType,
    NaturalLanguageClassifierSource,
    NaturalLanguageRouteResult,
    NaturalLanguageRouteType,
    ParameterExtractionDecision,
    RenderedExecutionResult,
)
from shared.schemas.runtime_messages import AgentState, Message
from shared.schemas.skill_acquisition import (
    SkillAcquisitionDependencyConfirmation,
    SkillAcquisitionRemoteConfirmation,
    SkillAcquisitionStatus,
)
from shared.schemas.task_triggers import TaskTriggerFailure, TaskTriggerStatus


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
        self._dialog_intent_classifier: Optional[
            Callable[[str, dict[str, Any]], DialogIntentDecision | dict[str, Any]]
        ] = None
        self._candidate_feedback_classifier: Optional[
            Callable[[str, dict[str, Any]], Awaitable[ConstraintMatchDecision | dict[str, Any]] | ConstraintMatchDecision | dict[str, Any]]
        ] = None
        self._parameter_extraction_classifier: Optional[
            Callable[[str, list[str], dict[str, Any]], Awaitable[dict[str, Any]] | dict[str, Any]]
        ] = None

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

    def _pending_state(self, session_id: str) -> dict[str, Any]:
        metadata = self._store.get_chat_session_metadata(session_id)
        pending = metadata.get("pending_interaction") or {}
        return pending if isinstance(pending, dict) else {}

    def _save_pending_state(
        self,
        session_id: str,
        pending: NaturalLanguagePendingState | dict[str, Any],
        *,
        status: str = "waiting_input",
    ) -> None:
        payload = (
            pending.model_dump(mode="json")
            if isinstance(pending, NaturalLanguagePendingState)
            else pending
        )
        self._store.update_chat_session_metadata(
            session_id,
            updates={"pending_interaction": payload},
            status=status,
        )

    def _clear_pending_state(self, session_id: str, *, status: str = "active") -> None:
        self._store.update_chat_session_metadata(
            session_id,
            remove_keys=["pending_interaction"],
            status=status,
        )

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
        resolved_session_id = self._ensure_session(session_id)
        p2_6b_result = await self._handle_p2_6b_interaction(
            prompt,
            resolved_session_id,
            run_id=session_id,
        )
        if p2_6b_result is not None:
            return p2_6b_result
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
                            "policy_evidence": self._chat_only_policy_evidence(
                                resolved_session_id
                            ),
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
                                            "policy_evidence": self._chat_only_policy_evidence(
                                                resolved_session_id
                                            ),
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
                    "policy_evidence": self._chat_only_policy_evidence(
                        resolved_session_id
                    ),
                },
            }

    async def _handle_p2_6b_interaction(
        self,
        prompt: str,
        session_id: str,
        *,
        run_id: str,
    ) -> Optional[dict[str, Any]]:
        pending = self._pending_state(session_id)
        if pending:
            return await self._handle_pending_interaction(
                prompt,
                session_id,
                run_id=run_id,
                pending=pending,
            )
        trigger_result = await self._maybe_start_trigger_interaction(
            prompt, session_id, run_id
        )
        if trigger_result is not None:
            self._store.append_chat_message(
                session_id,
                role="user",
                content=prompt,
                status="completed",
            )
            return trigger_result
        route_result = await route_natural_language_interaction(
            {
                "user_input": prompt,
                "user_id": "default_user",
                "source_run_id": run_id,
                "pending_state_summary": {},
            }
        )
        if getattr(route_result, "route_type", None) == "chat_only":
            self._store.update_chat_session_metadata(
                session_id,
                updates={
                    "chat_policy_evidence": self._route_policy_evidence(route_result),
                },
            )
            return None
        self._store.append_chat_message(
            session_id,
            role="user",
            content=prompt,
            status="completed",
        )
        self.last_error = ""
        return await self._handle_route_result(
            prompt,
            session_id,
            run_id,
            route_result,
        )

    async def _handle_route_result(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        route_result: Any,
    ) -> dict[str, Any]:
        if not isinstance(route_result, NaturalLanguageRouteResult):
            failure = self._dump_model(route_result)
            error_code = failure.get("error_code") or "ROUTE_FAILED"
            message = failure.get("message") or "没有可用能力完成这个请求。"
            recoverable = "可恢复" if failure.get("recoverable") else "不可恢复"
            content = f"无法完成这个复杂请求：{message}（{error_code}，{recoverable}）。"
            details = failure.get("details") or {}
            if details:
                content += " 我已保留结构化失败原因，未使用不匹配候选或 mock 结果冒充成功。"
            metadata = {"route_failure": failure}
            self._record_assistant_message(
                session_id,
                content=content,
                status="failed",
                step_count=1,
                agent_name="P2-6B-router",
            )
            return self._chat_return(content, "failed", session_id, run_id, metadata)

        metadata = self._route_metadata(route_result)
        if route_result.route_type == NaturalLanguageRouteType.SECOND_LEVEL_ROUTE:
            fallback_result = self._dump_model(route_result.fallback_result)
            if fallback_result.get("status") == "failed":
                return await self._handle_auto_compose_chat_result(
                    session_id,
                    run_id,
                    fallback_result,
                    original_user_input=prompt,
                    fallback_reason="route_auto_compose_fallback_failed",
                )
            if route_result.candidates:
                candidate = route_result.candidates[0]
                candidate_payload = candidate.model_dump(mode="json")
                presentation = self._candidate_presentation(candidate_payload)
                candidate_payload["presentation"] = presentation.model_dump(mode="json")
                pending = NaturalLanguagePendingState(
                    state_type=NaturalLanguagePendingStateType.CANDIDATE_CONFIRMATION,
                    original_user_input=prompt,
                    route_result=route_result.model_dump(mode="json"),
                    candidate=candidate_payload,
                    missing_inputs=list(candidate.required_inputs),
                    metadata={
                        **metadata,
                        "candidate_presentation": presentation.model_dump(mode="json"),
                    },
                )
                self._save_pending_state(session_id, pending)
                content = self._candidate_prompt(route_result)
                self._record_assistant_message(
                    session_id,
                    content=content,
                    status="waiting_input",
                    step_count=1,
                    agent_name="P2-6B-router",
                    execution=[
                        {
                            "step": 1,
                            "status": "candidate confirmation pending",
                            "tools": ["natural_language_interaction_route"],
                        }
                    ],
                )
                return self._chat_return(
                    content,
                    "waiting_input",
                    session_id,
                    run_id,
                    {
                        **metadata,
                        "pending_state": "candidate_confirmation",
                        "candidate_presentation": presentation.model_dump(mode="json"),
                    },
                    requires_input=True,
                )
            return await self._ask_for_clarification(
                prompt,
                session_id,
                run_id,
                route_result,
                metadata,
                "我判断这可能需要可复用能力，但没有找到可确认的候选。请补充目标、输入和期望输出。",
            )

        if route_result.route_type == NaturalLanguageRouteType.FIRST_LEVEL_ROUTE:
            return await self._start_first_level_acquisition(
                route_result.first_level_query or prompt,
                session_id,
                run_id,
                metadata,
            )

        if route_result.route_type == NaturalLanguageRouteType.CLARIFICATION_REQUIRED:
            question = " ".join(
                route_result.clarification_questions
                or ["请补充具体目标、输入和期望输出。"]
            )
            return await self._ask_for_clarification(
                prompt,
                session_id,
                run_id,
                route_result,
                metadata,
                "我还需要更多信息：" + question,
            )

        content = json.dumps(route_result.model_dump(mode="json"), ensure_ascii=False)
        self._record_assistant_message(
            session_id,
            content=content,
            status="completed",
            step_count=1,
            agent_name="P2-6B-router",
        )
        self._mark_session_active(session_id, agent_name="P2-6B-router", step_count=1)
        return self._chat_return(content, "success", session_id, run_id, metadata)

    async def _ask_for_clarification(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        route_result: NaturalLanguageRouteResult,
        metadata: dict[str, Any],
        content: str,
    ) -> dict[str, Any]:
        pending = NaturalLanguagePendingState(
            state_type=NaturalLanguagePendingStateType.CLARIFICATION,
            original_user_input=prompt,
            route_result=route_result.model_dump(mode="json"),
            metadata=metadata,
        )
        self._save_pending_state(session_id, pending)
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-6B-router",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {**metadata, "pending_state": "clarification"},
            requires_input=True,
        )

    async def _auto_compose_missing_capability_choice_pending(
        self,
        *,
        session_id: str,
        run_id: str,
        payload: dict[str, Any],
        original_user_input: str,
        fallback_reason: str,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any] | None:
        if payload.get("error_code") not in {
            "FIRST_LEVEL_ACQUISITION_FAILED",
            "FIRST_LEVEL_ACQUISITION_EXCEPTION",
        }:
            return None
        plan = payload.get("plan") or {}
        acquisition_results = payload.get("acquisition_results") or []
        first_level_needs = plan.get("first_level_needs") or []
        if not first_level_needs:
            first_level_needs = self._first_level_needs_from_failure_payload(
                payload, original_user_input
            )
        required = [
            str(item.get("reason") or item.get("query") or f"first_level_need_{index + 1}")
            for index, item in enumerate(first_level_needs)
            if isinstance(item, dict)
        ]
        covered: list[str] = []
        missing: list[str] = []
        missing_evidence: list[dict[str, Any]] = []
        for index, need in enumerate(first_level_needs):
            need_label = (
                str(need.get("reason") or need.get("query") or f"first_level_need_{index + 1}")
                if isinstance(need, dict)
                else f"first_level_need_{index + 1}"
            )
            result = acquisition_results[index] if index < len(acquisition_results) else {}
            status = str((result or {}).get("status") or "")
            if status in {"local_hit", "remote_install", "local_create_fallback"}:
                covered.append(need_label)
            else:
                missing.append(need_label)
                missing_evidence.append(
                    {
                        "capability_area": need_label,
                        "acquisition_status": status or "not_started",
                        "acquisition_evidence": result or {},
                    }
                )
        if not missing:
            details = payload.get("details") or {}
            query = str(details.get("query") or payload.get("message") or "first_level_capability")
            missing = [query]
            missing_evidence = [
                {
                    "capability_area": query,
                    "acquisition_status": str(details.get("status") or "failed"),
                    "acquisition_evidence": details,
                }
            ]
        recoverable = {
            "required_capability_areas": required or [*covered, *missing],
            "covered_capability_areas": covered,
            "missing_capability_areas": missing,
            "missing_acquisition_evidence": missing_evidence,
            "can_continue_remote_search": True,
            "can_continue_degraded": bool(covered),
            "choices": ["continue_remote_search", "continue_degraded", "cancel"],
            "policy_evidence": {
                "policy_source": "deterministic_guardrail",
                "confidence": 1.0,
                "normalized_inputs": {
                    "failure_stage": payload.get("stage", ""),
                    "error_code": payload.get("error_code", ""),
                },
                "fallback_reason": fallback_reason,
                "safety_blocks": [
                    {
                        "code": "missing_first_level_capability",
                        "message": "Auto-compose could not acquire all required first-level capabilities.",
                        "recoverable": True,
                    }
                ],
            },
        }
        pending = NaturalLanguagePendingState(
            state_type=NaturalLanguagePendingStateType.AUTO_COMPOSE_CAPABILITY_CHOICE,
            original_user_input=original_user_input,
            metadata={
                "pending_state": NaturalLanguagePendingStateType.AUTO_COMPOSE_CAPABILITY_CHOICE.value,
                "fallback_reason": fallback_reason,
                "auto_compose_failure": payload,
                "recoverable_capability_gap": recoverable,
                "dialog_intent": dialog_intent.model_dump(mode="json")
                if dialog_intent
                else {},
            },
        )
        self._save_pending_state(session_id, pending)
        content = (
            "自动创建完整候选时缺少部分一级能力，未用 mock 或不匹配能力冒充成功。"
            "你可以选择继续远程查找缺失能力、先用已覆盖能力生成基础方案，或取消。"
        )
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-8-auto-compose",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {
                "pending_state": NaturalLanguagePendingStateType.AUTO_COMPOSE_CAPABILITY_CHOICE.value,
                "recoverable_capability_gap": recoverable,
                "auto_compose_failure": payload,
                "policy_evidence": recoverable.get("policy_evidence") or {},
            },
            requires_input=True,
        )

    @staticmethod
    def _first_level_needs_from_failure_payload(
        payload: dict[str, Any],
        original_user_input: str,
    ) -> list[dict[str, Any]]:
        needs: list[dict[str, Any]] = []
        details = payload.get("details") if isinstance(payload.get("details"), dict) else {}
        detail_query = str(details.get("query") or "").strip()
        if detail_query:
            needs.append(
                {
                    "query": detail_query,
                    "reason": str(details.get("reason") or detail_query).strip(),
                }
            )
        for step in payload.get("explanation") or []:
            metadata = step.get("metadata") if isinstance(step, dict) else {}
            if not isinstance(metadata, dict):
                continue
            query = str(metadata.get("query") or "").strip()
            if not query:
                continue
            reason = str(metadata.get("reason") or query).strip()
            if not any(item.get("query") == query for item in needs):
                needs.append({"query": query, "reason": reason})
        if needs:
            return needs
        message = str(payload.get("message") or original_user_input or "first_level_capability")
        return [{"query": message, "reason": message}]

    async def _handle_pending_interaction(
        self,
        prompt: str,
        session_id: str,
        *,
        run_id: str,
        pending: dict[str, Any],
    ) -> dict[str, Any]:
        self._store.append_chat_message(
            session_id,
            role="user",
            content=prompt,
            status="completed",
        )
        state_type = pending.get("state_type")
        intent = await self._classify_dialog_intent(prompt, pending)
        if state_type in {
            NaturalLanguagePendingStateType.AUTO_COMPOSE_REMOTE_CONFIRMATION.value,
            NaturalLanguagePendingStateType.AUTO_COMPOSE_DEPENDENCY_CONFIRMATION.value,
        }:
            return await self._continue_auto_compose_acquisition(
                prompt, session_id, run_id, pending, dialog_intent=intent
            )
        if state_type == NaturalLanguagePendingStateType.AUTO_COMPOSE_CAPABILITY_CHOICE.value:
            return await self._handle_auto_compose_capability_choice(
                prompt, session_id, run_id, pending, dialog_intent=intent
            )
        if state_type == NaturalLanguagePendingStateType.EXECUTION_RECOVERY_CHOICE.value:
            return await self._handle_execution_recovery_choice(
                prompt, session_id, run_id, pending, dialog_intent=intent
            )
        if state_type == NaturalLanguagePendingStateType.CANDIDATE_CONFIRMATION.value:
            if self._should_recompose_candidate(intent):
                return await self._start_candidate_rejection_auto_compose(
                    prompt, session_id, run_id, pending, dialog_intent=intent
                )
            if intent.intent == DialogIntentType.REJECT_OR_CANCEL and intent.safe_to_advance:
                self._clear_pending_state(session_id)
                content = "已取消这个候选。你可以重新描述需求，我会重新判断。"
                self._record_assistant_message(
                    session_id,
                    content=content,
                    status="completed",
                    step_count=1,
                    agent_name="P2-6B-router",
                )
                return self._chat_return(
                    content,
                    "success",
                    session_id,
                    run_id,
                    {
                        "pending_state": "cancelled",
                        "dialog_intent": intent.model_dump(mode="json"),
                    },
                )
            if intent.intent != DialogIntentType.CONFIRM_CANDIDATE or not intent.safe_to_advance:
                content = "请确认是否使用这个候选，或者告诉我取消。"
                self._record_assistant_message(
                    session_id,
                    content=content,
                    status="waiting_input",
                    step_count=1,
                    agent_name="P2-6B-router",
                )
                return self._chat_return(
                    content,
                    "waiting_input",
                    session_id,
                    run_id,
                    {
                        "pending_state": state_type,
                        "dialog_intent": intent.model_dump(mode="json"),
                    },
                    requires_input=True,
                )
            return await self._collect_or_confirm_parameters(
                prompt, session_id, run_id, pending, dialog_intent=intent
            )

        if state_type == NaturalLanguagePendingStateType.INPUT_COMPLETION.value:
            return await self._collect_or_confirm_parameters(
                prompt, session_id, run_id, pending, dialog_intent=intent
            )

        if state_type == NaturalLanguagePendingStateType.PARAMETER_CONFIRMATION.value:
            if intent.intent == DialogIntentType.REJECT_OR_CANCEL and intent.safe_to_advance:
                next_pending = dict(pending)
                next_pending["state_type"] = NaturalLanguagePendingStateType.INPUT_COMPLETION.value
                self._save_pending_state(session_id, next_pending)
                content = "好的，请重新提供需要修改的参数。"
                self._record_assistant_message(
                    session_id,
                    content=content,
                    status="waiting_input",
                    step_count=1,
                    agent_name="P2-6B-router",
                )
                return self._chat_return(
                    content,
                    "waiting_input",
                    session_id,
                    run_id,
                    {
                        "pending_state": "input_completion",
                        "dialog_intent": intent.model_dump(mode="json"),
                    },
                    requires_input=True,
                )
            if intent.intent != DialogIntentType.CONFIRM_EXECUTION or not intent.safe_to_advance:
                content = "请确认是否按这些参数执行，或说明要修改什么。"
                self._record_assistant_message(
                    session_id,
                    content=content,
                    status="waiting_input",
                    step_count=1,
                    agent_name="P2-6B-router",
                )
                return self._chat_return(
                    content,
                    "waiting_input",
                    session_id,
                    run_id,
                    {
                        "pending_state": state_type,
                        "dialog_intent": intent.model_dump(mode="json"),
                    },
                    requires_input=True,
                )
            return await self._execute_pending_second_level(
                session_id, run_id, pending, dialog_intent=intent
            )

        if state_type in {
            NaturalLanguagePendingStateType.REMOTE_CONFIRMATION.value,
            NaturalLanguagePendingStateType.DEPENDENCY_CONFIRMATION.value,
        }:
            return await self._continue_first_level_acquisition(
                prompt, session_id, run_id, pending
            )

        if state_type == NaturalLanguagePendingStateType.CLARIFICATION.value:
            original = pending.get("original_user_input") or ""
            combined = f"{original}\n补充信息：{prompt}".strip()
            route_result = await route_natural_language_interaction(
                {
                    "user_input": combined,
                    "user_id": "default_user",
                    "source_run_id": run_id,
                    "pending_state_summary": pending,
                }
            )
            self._clear_pending_state(session_id)
            return await self._handle_route_result(
                combined, session_id, run_id, route_result
            )

        if state_type == NaturalLanguagePendingStateType.POST_EXECUTION_REVIEW.value:
            return await self._handle_post_execution_review(
                prompt, session_id, run_id, pending, dialog_intent=intent
            )

        if state_type == NaturalLanguagePendingStateType.TRIGGER_CLARIFICATION.value:
            return await self._handle_trigger_clarification(
                prompt, session_id, run_id, pending
            )

        if state_type == NaturalLanguagePendingStateType.TRIGGER_CONFIRMATION.value:
            return await self._handle_trigger_confirmation(
                prompt, session_id, run_id, pending, dialog_intent=intent
            )

        self._clear_pending_state(session_id)
        content = "当前待处理状态无法继续，我已清除状态。请重新描述需求。"
        self._record_assistant_message(
            session_id,
            content=content,
            status="failed",
            step_count=1,
            agent_name="P2-6B-router",
        )
        return self._chat_return(
            content, "failed", session_id, run_id, {"pending_state": state_type}
        )

    async def _maybe_start_trigger_interaction(
        self, prompt: str, session_id: str, run_id: str
    ) -> Optional[dict[str, Any]]:
        normalized = (prompt or "").strip().lower()
        if not self._looks_like_trigger_request(normalized):
            return None
        action = self._trigger_action(normalized)
        user_id = "default_user"
        if action in {"pause", "resume", "disable"}:
            triggers = self._dump_model(list_task_triggers(user_id)).get("items") or []
            candidates = [
                item
                for item in triggers
                if item.get("status")
                in {TaskTriggerStatus.ACTIVE.value, TaskTriggerStatus.PAUSED.value}
            ]
            target = self._match_trigger_from_prompt(prompt, candidates)
            if target is None:
                pending = NaturalLanguagePendingState(
                    state_type=NaturalLanguagePendingStateType.TRIGGER_CLARIFICATION,
                    original_user_input=prompt,
                    metadata={
                        "trigger_action": action,
                        "missing": ["target_trigger"],
                        "candidate_triggers": candidates[:5],
                    },
                )
                self._save_pending_state(session_id, pending)
                return self._trigger_waiting_return(
                    session_id,
                    run_id,
                    "我需要确认要管理哪一个定时任务。请提供 trigger_id，或先查看你的定时任务列表。",
                    {
                        "pending_state": "trigger_clarification",
                        "trigger_action": action,
                        "missing": ["target_trigger"],
                        "triggers": candidates[:5],
                        "policy_evidence": self._trigger_guardrail_evidence(
                            "trigger_target_missing",
                            normalized_inputs={"trigger_action": action},
                            safety_blocks=[
                                {
                                    "code": "missing_target_trigger",
                                    "reason": "Trigger control cannot mutate without an explicit target.",
                                }
                            ],
                            next_action="clarify_target_trigger",
                        ),
                    },
                )
            pending = NaturalLanguagePendingState(
                state_type=NaturalLanguagePendingStateType.TRIGGER_CONFIRMATION,
                original_user_input=prompt,
                metadata={"trigger_action": action, "trigger": target},
            )
            self._save_pending_state(session_id, pending)
            content = f"确认要{self._trigger_action_label(action)}定时任务 {target.get('trigger_id')} 吗？确认后才会修改。"
            return self._trigger_waiting_return(
                session_id,
                run_id,
                content,
                {
                    "pending_state": "trigger_confirmation",
                    "trigger_action": action,
                    "trigger": target,
                    "policy_evidence": self._trigger_guardrail_evidence(
                        "trigger_control_requires_confirmation",
                        normalized_inputs={
                            "trigger_action": action,
                            "trigger_id": target.get("trigger_id"),
                        },
                        safety_blocks=[
                            {
                                "code": "mutation_requires_confirmation",
                                "reason": "Trigger control is blocked until explicit confirmation.",
                            }
                        ],
                        next_action="await_trigger_confirmation",
                    ),
                },
            )

        proposal = await self._build_trigger_create_proposal(prompt, user_id)
        if proposal.get("missing"):
            pending = NaturalLanguagePendingState(
                state_type=NaturalLanguagePendingStateType.TRIGGER_CLARIFICATION,
                original_user_input=prompt,
                metadata={
                    "trigger_action": "create",
                    "missing": proposal["missing"],
                    "partial_proposal": proposal.get("partial_proposal") or {},
                },
            )
            self._save_pending_state(session_id, pending)
            return self._trigger_waiting_return(
                session_id,
                run_id,
                "创建定时任务还缺少信息：" + "、".join(proposal["missing"]) + "。请补充后我再确认。",
                {
                    "pending_state": "trigger_clarification",
                    "missing": proposal["missing"],
                    "partial_proposal": proposal.get("partial_proposal") or {},
                    "policy_evidence": self._trigger_guardrail_evidence(
                        "trigger_create_missing_inputs",
                        normalized_inputs=proposal.get("partial_proposal") or {},
                        safety_blocks=[
                            {
                                "code": "missing_trigger_inputs",
                                "reason": "Trigger creation cannot continue without required asset/time inputs.",
                                "missing": proposal["missing"],
                            }
                        ],
                        next_action="clarify_trigger_inputs",
                    ),
                },
            )
        pending = NaturalLanguagePendingState(
            state_type=NaturalLanguagePendingStateType.TRIGGER_CONFIRMATION,
            original_user_input=prompt,
            metadata={"trigger_action": "create", "proposal": proposal["request"]},
        )
        self._save_pending_state(session_id, pending)
        request = proposal["request"]
        content = (
            f"我会为个人空间能力 {request['asset_id']} 创建 {request['trigger_type']} 定时任务，"
            f"输入为 {json.dumps(request.get('input_values') or {}, ensure_ascii=False)}。请确认后创建。"
        )
        return self._trigger_waiting_return(
            session_id,
            run_id,
            content,
            {
                "pending_state": "trigger_confirmation",
                "trigger_action": "create",
                "proposed_trigger": request,
                "policy_evidence": self._trigger_guardrail_evidence(
                    "trigger_create_requires_confirmation",
                    normalized_inputs=request,
                    safety_blocks=[
                        {
                            "code": "mutation_requires_confirmation",
                            "reason": "Trigger creation is blocked until explicit confirmation.",
                        }
                    ],
                    next_action="await_trigger_confirmation",
                ),
            },
        )

    async def _handle_trigger_confirmation(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        intent = dialog_intent or await self._classify_dialog_intent(prompt, pending)
        if intent.intent == DialogIntentType.REJECT_OR_CANCEL and intent.safe_to_advance:
            self._clear_pending_state(session_id)
            return self._chat_return(
                "已取消定时任务操作。",
                "success",
                session_id,
                run_id,
                {
                    "pending_state": "trigger_confirmation_cancelled",
                    "dialog_intent": intent.model_dump(mode="json"),
                    "policy_evidence": intent.policy_evidence,
                },
            )
        if intent.intent != DialogIntentType.CONFIRM_EXECUTION or not intent.safe_to_advance:
            return self._trigger_waiting_return(
                session_id,
                run_id,
                "请明确回复“确认”继续，或回复“取消”。",
                {
                    "pending_state": "trigger_confirmation",
                    "dialog_intent": intent.model_dump(mode="json"),
                    "policy_evidence": intent.policy_evidence,
                },
            )

        metadata = pending.get("metadata") or {}
        action = metadata.get("trigger_action")
        if action == "create":
            result = create_task_trigger(metadata.get("proposal") or {})
        else:
            trigger = metadata.get("trigger") or {}
            trigger_id = trigger.get("trigger_id", "")
            user_id = trigger.get("user_id", "default_user")
            if action == "pause":
                result = pause_task_trigger(trigger_id, user_id)
            elif action == "resume":
                result = resume_task_trigger(trigger_id, user_id)
            elif action == "disable":
                result = disable_task_trigger(trigger_id, user_id)
            else:
                result = TaskTriggerFailure(
                    stage="contract_validation_failed",
                    error_code="UNKNOWN_TRIGGER_ACTION",
                    message="Unknown trigger action.",
                    details={"action": action},
                    recoverable=True,
                )
        payload = self._dump_model(result)
        if payload.get("status") == "failed":
            return self._chat_return(
                "定时任务操作失败：" + payload.get("message", ""),
                "failed",
                session_id,
                run_id,
                {
                    "trigger_failure": payload,
                    "dialog_intent": intent.model_dump(mode="json"),
                    "policy_evidence": intent.policy_evidence,
                },
            )
        self._clear_pending_state(session_id)
        content = "定时任务已创建。" if action == "create" else "定时任务已更新。"
        return self._chat_return(
            content,
            "success",
            session_id,
            run_id,
            {
                "trigger_result": payload,
                "trigger_action": action,
                "dialog_intent": intent.model_dump(mode="json"),
                "policy_evidence": intent.policy_evidence,
            },
        )

    async def _handle_trigger_clarification(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
    ) -> dict[str, Any]:
        metadata = pending.get("metadata") or {}
        action = metadata.get("trigger_action")
        original = pending.get("original_user_input") or ""
        combined = f"{original}\n补充信息：{prompt}".strip()
        user_id = "default_user"

        if action == "create":
            proposal = await self._build_trigger_create_proposal(combined, user_id)
            if proposal.get("missing"):
                next_pending = NaturalLanguagePendingState(
                    state_type=NaturalLanguagePendingStateType.TRIGGER_CLARIFICATION,
                    original_user_input=combined,
                    metadata={
                        "trigger_action": "create",
                        "missing": proposal["missing"],
                        "partial_proposal": proposal.get("partial_proposal") or {},
                    },
                )
                self._save_pending_state(session_id, next_pending)
                return self._trigger_waiting_return(
                    session_id,
                    run_id,
                    "创建定时任务还缺少信息：" + "、".join(proposal["missing"]) + "。请继续补充。",
                    {
                        "pending_state": "trigger_clarification",
                        "missing": proposal["missing"],
                        "partial_proposal": proposal.get("partial_proposal") or {},
                        "policy_evidence": self._trigger_guardrail_evidence(
                            "trigger_create_missing_inputs",
                            normalized_inputs=proposal.get("partial_proposal") or {},
                            safety_blocks=[
                                {
                                    "code": "missing_trigger_inputs",
                                    "reason": "Trigger creation cannot continue without required asset/time inputs.",
                                    "missing": proposal["missing"],
                                }
                            ],
                            next_action="clarify_trigger_inputs",
                        ),
                    },
                )

            confirmation = NaturalLanguagePendingState(
                state_type=NaturalLanguagePendingStateType.TRIGGER_CONFIRMATION,
                original_user_input=combined,
                metadata={"trigger_action": "create", "proposal": proposal["request"]},
            )
            self._save_pending_state(session_id, confirmation)
            request = proposal["request"]
            content = (
                f"我会为个人空间能力 {request['asset_id']} 创建 {request['trigger_type']} 定时任务，"
                f"输入为 {json.dumps(request.get('input_values') or {}, ensure_ascii=False)}。请确认后创建。"
            )
            return self._trigger_waiting_return(
                session_id,
                run_id,
                content,
                {
                    "pending_state": "trigger_confirmation",
                    "trigger_action": "create",
                    "proposed_trigger": request,
                    "policy_evidence": self._trigger_guardrail_evidence(
                        "trigger_create_requires_confirmation",
                        normalized_inputs=request,
                        safety_blocks=[
                            {
                                "code": "mutation_requires_confirmation",
                                "reason": "Trigger creation is blocked until explicit confirmation.",
                            }
                        ],
                        next_action="await_trigger_confirmation",
                    ),
                },
            )

        if action in {"pause", "resume", "disable"}:
            triggers = self._dump_model(list_task_triggers(user_id)).get("items") or []
            candidates = [
                item
                for item in triggers
                if item.get("status")
                in {TaskTriggerStatus.ACTIVE.value, TaskTriggerStatus.PAUSED.value}
            ]
            target = self._match_trigger_from_prompt(combined, candidates)
            if target is None:
                next_pending = NaturalLanguagePendingState(
                    state_type=NaturalLanguagePendingStateType.TRIGGER_CLARIFICATION,
                    original_user_input=combined,
                    metadata={
                        "trigger_action": action,
                        "missing": ["target_trigger"],
                        "candidate_triggers": candidates[:5],
                    },
                )
                self._save_pending_state(session_id, next_pending)
                return self._trigger_waiting_return(
                    session_id,
                    run_id,
                    "我仍需要确认要管理哪一个定时任务。请提供 trigger_id。",
                    {
                        "pending_state": "trigger_clarification",
                        "trigger_action": action,
                        "missing": ["target_trigger"],
                        "triggers": candidates[:5],
                        "policy_evidence": self._trigger_guardrail_evidence(
                            "trigger_target_missing",
                            normalized_inputs={"trigger_action": action},
                            safety_blocks=[
                                {
                                    "code": "missing_target_trigger",
                                    "reason": "Trigger control cannot mutate without an explicit target.",
                                }
                            ],
                            next_action="clarify_target_trigger",
                        ),
                    },
                )

            confirmation = NaturalLanguagePendingState(
                state_type=NaturalLanguagePendingStateType.TRIGGER_CONFIRMATION,
                original_user_input=combined,
                metadata={"trigger_action": action, "trigger": target},
            )
            self._save_pending_state(session_id, confirmation)
            content = f"确认要{self._trigger_action_label(action)}定时任务 {target.get('trigger_id')} 吗？确认后才会修改。"
            return self._trigger_waiting_return(
                session_id,
                run_id,
                content,
                {
                    "pending_state": "trigger_confirmation",
                    "trigger_action": action,
                    "trigger": target,
                    "policy_evidence": self._trigger_guardrail_evidence(
                        "trigger_control_requires_confirmation",
                        normalized_inputs={
                            "trigger_action": action,
                            "trigger_id": target.get("trigger_id"),
                        },
                        safety_blocks=[
                            {
                                "code": "mutation_requires_confirmation",
                                "reason": "Trigger control is blocked until explicit confirmation.",
                            }
                        ],
                        next_action="await_trigger_confirmation",
                    ),
                },
            )

        self._clear_pending_state(session_id)
        return self._chat_return(
            "当前定时任务补充状态无法继续，我已清除状态。请重新描述需求。",
            "failed",
            session_id,
            run_id,
            {
                "pending_state": "trigger_clarification",
                "trigger_action": action,
                "policy_evidence": self._trigger_guardrail_evidence(
                    "trigger_clarification_invalid_state",
                    normalized_inputs={"trigger_action": action},
                    safety_blocks=[
                        {
                            "code": "invalid_trigger_pending_state",
                            "reason": "Pending trigger state did not contain a supported action.",
                        }
                    ],
                    next_action="restart_trigger_request",
                ),
            },
        )

    @staticmethod
    def _trigger_guardrail_evidence(
        reason: str,
        *,
        normalized_inputs: dict[str, Any] | None = None,
        safety_blocks: list[dict[str, Any]] | None = None,
        next_action: str = "",
    ) -> dict[str, Any]:
        return {
            "policy_source": "deterministic_guardrail",
            "confidence": 1.0,
            "normalized_inputs": normalized_inputs or {},
            "field_sources": {},
            "schema_errors": [],
            "fallback_reason": reason,
            "safety_blocks": safety_blocks or [],
            "next_action": next_action,
        }

    async def _build_trigger_create_proposal(self, prompt: str, user_id: str) -> dict[str, Any]:
        assets = self._dump_model(list_second_level_skill_assets(user_id)).get("items") or []
        active_assets = [
            item
            for item in assets
            if item.get("status") == PersonalAssetStatus.ACTIVE.value
        ]
        asset = self._match_asset_from_prompt(prompt, active_assets)
        schedule = self._parse_trigger_schedule(prompt)
        missing: list[str] = []
        if asset is None:
            missing.append("要运行的个人空间能力")
        if schedule is None:
            missing.append("时间或频率")
        if missing:
            partial: dict[str, Any] = {
                "input_values": self._trigger_input_values(prompt, asset or {}),
            }
            if asset is not None:
                partial["asset"] = asset
                partial["asset_id"] = asset.get("asset_id")
            if schedule is not None:
                partial.update(schedule)
            return {"missing": missing, "partial_proposal": partial}
        assert asset is not None and schedule is not None
        input_values = self._trigger_input_values(prompt, asset)
        mapped = await policy_service.normalize_arguments(
            PolicyContext(
                policy_task=PolicyTask.TOOL_ARGUMENTS,
                user_text=prompt,
                known_inputs=input_values,
                required_inputs=["query"] if "query" in input_values else [],
                skill_context={"asset": asset},
                tool_context={
                    "tool_name": "task_trigger_create",
                    "allowed_fields": list(dict.fromkeys([*input_values.keys()])),
                },
                risk_level=PolicyRisk.HIGH,
            ),
            fallback_inputs=input_values,
        )
        return {
            "request": {
                "user_id": user_id,
                "asset_id": asset["asset_id"],
                "trigger_type": schedule["trigger_type"],
                "schedule": schedule["schedule"],
                "timezone": "Asia/Shanghai",
                "input_values": mapped.normalized_inputs or input_values,
                "policy_evidence": policy_service.evidence(mapped),
            }
        }

    def _parse_trigger_schedule(self, prompt: str) -> Optional[dict[str, Any]]:
        normalized = (prompt or "").lower()
        hour = self._extract_hour(normalized) or 8
        if "每天" in normalized or "daily" in normalized:
            return {"trigger_type": "daily", "schedule": {"time_of_day": f"{hour:02d}:00"}}
        if "每周" in normalized or "weekly" in normalized:
            weekday = 0
            for label, value in {
                "周一": 0,
                "星期一": 0,
                "monday": 0,
                "周二": 1,
                "星期二": 1,
                "周三": 2,
                "星期三": 2,
                "周四": 3,
                "星期四": 3,
                "周五": 4,
                "星期五": 4,
                "周六": 5,
                "星期六": 5,
                "周日": 6,
                "周天": 6,
                "星期日": 6,
                "sunday": 6,
            }.items():
                if label in normalized:
                    weekday = value
                    break
            return {
                "trigger_type": "weekly",
                "schedule": {"weekday": weekday, "time_of_day": f"{hour:02d}:00"},
            }
        if "明天" in normalized or "tomorrow" in normalized:
            shanghai_tz = dt.timezone(dt.timedelta(hours=8))
            target = (dt.datetime.now(dt.timezone.utc).astimezone(shanghai_tz) + dt.timedelta(days=1)).replace(
                hour=hour, minute=0, second=0, microsecond=0
            )
            return {
                "trigger_type": "one_shot",
                "schedule": {"run_at": target.astimezone(dt.timezone.utc).isoformat()},
            }
        match = re.search(r"(20\d{2}-\d{2}-\d{2})[ t](\d{1,2}:\d{2})", normalized)
        if match:
            return {
                "trigger_type": "one_shot",
                "schedule": {"run_at": f"{match.group(1)}T{match.group(2)}:00+08:00"},
            }
        return None

    @staticmethod
    def _extract_hour(text: str) -> Optional[int]:
        match = re.search(r"(\d{1,2})\s*(?:点|:00|am|pm)", text)
        if not match:
            return None
        hour = int(match.group(1))
        if ("下午" in text or "pm" in text) and hour < 12:
            hour += 12
        return hour if 0 <= hour <= 23 else None

    @staticmethod
    def _trigger_input_values(prompt: str, asset: dict[str, Any]) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for key in ("default_inputs", "last_successful_inputs"):
            source = asset.get(key) if isinstance(asset, dict) else {}
            if isinstance(source, dict):
                values.update(
                    {
                        str(input_key): input_value
                        for input_key, input_value in source.items()
                        if input_value not in (None, "")
                    }
                )

        known_keys = {"query"}
        required = list(dict.fromkeys([*values.keys(), *known_keys]))
        explicit = ChatAgentRuntime._extract_explicit_inputs(prompt, required)

        if explicit:
            values.update(explicit)

        if not values.get("query"):
            if not values:
                values["query"] = prompt.strip() or asset.get("display_name", "")
            elif asset.get("display_name"):
                values["query"] = asset.get("display_name", "")
        return values

    @staticmethod
    def _looks_like_trigger_request(text: str) -> bool:
        if any(term in text for term in ["暂停", "继续", "恢复", "pause", "resume"]):
            return any(term in text for term in ["定时", "任务", "trigger", "schedule"])
        has_schedule = any(
            term in text
            for term in ["每天", "每周", "定时", "schedule", "trigger", "daily", "weekly"]
        )
        has_one_shot = any(term in text for term in ["明天", "tomorrow"]) and any(
            term in text for term in ["运行", "执行", "run"]
        )
        has_action = any(term in text for term in ["运行", "执行", "更新", "刷新", "run", "update"])
        return (has_schedule and has_action) or has_one_shot

    @staticmethod
    def _trigger_action(text: str) -> str:
        if any(term in text for term in ["暂停", "pause"]):
            return "pause"
        if any(term in text for term in ["继续", "恢复", "resume"]):
            return "resume"
        if any(term in text for term in ["停用", "禁用", "disable"]):
            return "disable"
        return "create"

    @staticmethod
    def _trigger_action_label(action: str) -> str:
        return {"pause": "暂停", "resume": "继续", "disable": "停用"}.get(action, action)

    @staticmethod
    def _match_asset_from_prompt(prompt: str, assets: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
        if len(assets) == 1:
            return assets[0]
        lowered = prompt.lower()
        id_matches = [
            asset
            for asset in assets
            if str(asset.get("asset_id", "")).lower()
            and str(asset.get("asset_id", "")).lower() in lowered
        ]
        if len(id_matches) == 1:
            return id_matches[0]
        matches = []
        for asset in assets:
            haystack = " ".join(
                [
                    str(asset.get("asset_id", "")),
                    str(asset.get("display_name", "")),
                    str(asset.get("description", "")),
                    " ".join(asset.get("tags") or []),
                ]
            ).lower()
            if "天气" in lowered and "天气" in haystack:
                matches.append(asset)
        return matches[0] if len(matches) == 1 else None

    @staticmethod
    def _match_trigger_from_prompt(prompt: str, triggers: list[dict[str, Any]]) -> Optional[dict[str, Any]]:
        if len(triggers) == 1:
            return triggers[0]
        lowered = prompt.lower()
        matches = [item for item in triggers if str(item.get("trigger_id", "")).lower() in lowered]
        return matches[0] if len(matches) == 1 else None

    def _trigger_waiting_return(
        self,
        session_id: str,
        run_id: str,
        content: str,
        metadata: dict[str, Any],
    ) -> dict[str, Any]:
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-7-trigger",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            metadata,
            requires_input=True,
        )

    async def _collect_or_confirm_parameters(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        candidate = pending.get("candidate") or {}
        required = list(candidate.get("required_inputs") or pending.get("missing_inputs") or ["query"])
        values = dict(pending.get("collected_inputs") or {})
        extraction = await self._extract_parameters(
            pending=pending,
            current_reply=prompt,
            required=required,
            dialog_intent=dialog_intent,
        )
        values.update(extraction.values)
        missing = [key for key in required if not values.get(key)]
        if missing:
            next_pending = dict(pending)
            next_pending.update(
                {
                    "state_type": NaturalLanguagePendingStateType.INPUT_COMPLETION.value,
                    "collected_inputs": values,
                    "missing_inputs": missing,
                    "metadata": {
                        **(pending.get("metadata") or {}),
                        "parameter_extraction": extraction.model_dump(mode="json"),
                        "dialog_intent": dialog_intent.model_dump(mode="json")
                        if dialog_intent
                        else {},
                    },
                }
            )
            self._save_pending_state(session_id, next_pending)
            content = f"还需要补充这些参数：{', '.join(missing)}。"
            self._record_assistant_message(
                session_id,
                content=content,
                status="waiting_input",
                step_count=1,
                agent_name="P2-6B-router",
            )
            return self._chat_return(
                content,
                "waiting_input",
                session_id,
                run_id,
                {
                    "pending_state": "input_completion",
                    "missing_inputs": missing,
                    "parameter_extraction": extraction.model_dump(mode="json"),
                    "dialog_intent": dialog_intent.model_dump(mode="json")
                    if dialog_intent
                    else {},
                },
                requires_input=True,
            )
        next_pending = dict(pending)
        next_pending.update(
            {
                "state_type": NaturalLanguagePendingStateType.PARAMETER_CONFIRMATION.value,
                "collected_inputs": values,
                "missing_inputs": [],
                "metadata": {
                    **(pending.get("metadata") or {}),
                    "parameter_extraction": extraction.model_dump(mode="json"),
                    "dialog_intent": dialog_intent.model_dump(mode="json")
                    if dialog_intent
                    else {},
                },
            }
        )
        self._save_pending_state(session_id, next_pending)
        content = "我将使用这些参数执行：" + json.dumps(values, ensure_ascii=False) + "。请确认是否执行。"
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-6B-router",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {
                "pending_state": "parameter_confirmation",
                "inputs": values,
                "parameter_extraction": extraction.model_dump(mode="json"),
                "dialog_intent": dialog_intent.model_dump(mode="json")
                if dialog_intent
                else {},
            },
            requires_input=True,
        )

    async def _execute_pending_second_level(
        self,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        candidate = pending.get("candidate") or {}
        inputs = self._execution_context_inputs(
            pending.get("original_user_input") or "",
            pending.get("collected_inputs") or {},
        )
        timeout_seconds, timeout_source = self._second_level_execution_timeout_policy(candidate)
        try:
            result = await asyncio.wait_for(
                execute_second_level_skill(
                    {
                        "second_level_skill_id": candidate.get("second_level_skill_id"),
                        "inputs": inputs,
                        "user_id": "default_user",
                        "source_run_id": run_id,
                    }
                ),
                timeout=timeout_seconds,
            )
        except asyncio.TimeoutError:
            failure = {
                "failure_type": "provider_timeout",
                "error_code": "second_level_execution_timeout",
                "message": f"二级能力执行超过 {timeout_seconds:.0f} 秒仍未完成。",
                "recoverable": True,
                "timeout_seconds": timeout_seconds,
                "timeout_source": timeout_source,
            }
            return self._execution_recovery_pending_return(
                session_id=session_id,
                run_id=run_id,
                content=self._render_failure_response(failure),
                original_user_input=pending.get("original_user_input") or "",
                failure_evidence=failure,
                confirmed_inputs=inputs,
                metadata={
                    **(pending.get("metadata") or {}),
                    "second_level_skill_id": candidate.get("second_level_skill_id"),
                    "execution_timeout": {
                        "timeout_seconds": timeout_seconds,
                        "source": timeout_source,
                    },
                    "dialog_intent": dialog_intent.model_dump(mode="json")
                    if dialog_intent
                    else {},
                },
                candidate=candidate,
            )
        payload = self._dump_model(result)
        success = payload.get("status") != "failed"
        execution_summary = payload.get("output_summary") or {
            "status": payload.get("status", ""),
            "error_code": payload.get("error_code", ""),
            "message": payload.get("message", ""),
            "details": payload.get("details", {}),
        }
        rendered = self._render_execution_result(
            original_user_request=pending.get("original_user_input") or "",
            candidate=candidate,
            inputs=inputs,
            execution_payload=payload,
            execution_summary=execution_summary,
        )
        provider_blocking_limitations = {
            "mock_provider_rejected",
            "provider_error",
            "provider_empty_result",
        }
        provider_blocked = bool(
            provider_blocking_limitations.intersection(set(rendered.limitations or []))
        )
        if provider_blocked and payload.get("status") != "failed":
            payload = {
                **payload,
                "status": "failed",
                "error_code": next(
                    item
                    for item in rendered.limitations
                    if item in provider_blocking_limitations
                ),
                "message": rendered.user_facing_answer,
            }
            execution_summary = {
                **execution_summary,
                "success": False,
                "error_code": payload["error_code"],
                "message": rendered.user_facing_answer,
            }
            success = False
        if not success:
            failure = {
                "failure_type": "provider_failure",
                "error_code": payload.get("error_code") or "second_level_execution_failed",
                "message": (
                    payload.get("message")
                    or execution_summary.get("message")
                    or rendered.user_facing_answer
                    or "二级能力执行失败。"
                ),
                "recoverable": True,
                "execution": payload,
                "rendered_execution": rendered.model_dump(mode="json"),
            }
            return self._execution_recovery_pending_return(
                session_id=session_id,
                run_id=run_id,
                content=self._render_failure_response(failure),
                original_user_input=pending.get("original_user_input") or "",
                failure_evidence=failure,
                confirmed_inputs=inputs,
                metadata={
                    **(pending.get("metadata") or {}),
                    "second_level_skill_id": candidate.get("second_level_skill_id"),
                    "execution": payload,
                    "rendered_execution": rendered.model_dump(mode="json"),
                    "dialog_intent": dialog_intent.model_dump(mode="json")
                    if dialog_intent
                    else {},
                },
                candidate=candidate,
            )
        review_metadata = {
            **(pending.get("metadata") or {}),
            "pending_state": NaturalLanguagePendingStateType.POST_EXECUTION_REVIEW.value,
            "second_level_skill_id": candidate.get("second_level_skill_id"),
            "candidate_source": candidate.get("source", ""),
            "source_run_id": run_id,
            "execution_run_id": payload.get("run_id"),
            "execution_status": payload.get("status", "completed" if success else "failed"),
            "execution_summary": execution_summary,
            "rendered_execution": rendered.model_dump(mode="json"),
            "dialog_intent": dialog_intent.model_dump(mode="json")
            if dialog_intent
            else {},
            "execution": payload,
            "auto_composition": candidate.get("auto_composition") or {},
        }
        review_pending = dict(pending)
        review_pending.update(
            {
                "state_type": NaturalLanguagePendingStateType.POST_EXECUTION_REVIEW.value,
                "collected_inputs": inputs,
                "missing_inputs": [],
                "metadata": review_metadata,
            }
        )
        self._save_pending_state(session_id, review_pending)
        content = rendered.user_facing_answer
        content += "\n是否保存这个可复用能力到个人空间？如果不满意，也可以直接说明希望如何调整；如果不需要保存，可以回复“结束”或“不保存”。"
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-6B-executor",
            execution=[
                {
                    "step": 1,
                    "status": "second-level execution completed" if success else "second-level execution failed",
                    "tools": ["execute_second_level_skill"],
                }
            ],
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {
                "pending_state": NaturalLanguagePendingStateType.POST_EXECUTION_REVIEW.value,
                "execution": payload,
                "rendered_execution": rendered.model_dump(mode="json"),
                "dialog_intent": dialog_intent.model_dump(mode="json")
                if dialog_intent
                else {},
            },
            requires_input=True,
        )

    def _execution_context_inputs(self, original: str, inputs: dict[str, Any]) -> dict[str, Any]:
        values = self._adjustment_validation_inputs(original, "", inputs)
        if not values.get("query"):
            values["query"] = original
        return values

    async def _handle_post_execution_review(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        intent = dialog_intent or await self._classify_dialog_intent(prompt, pending)
        if intent.intent == DialogIntentType.ADJUSTMENT_REQUEST and intent.safe_to_advance:
            return await self._start_post_execution_adjustment(
                prompt, session_id, run_id, pending, dialog_intent=intent
            )
        if intent.intent == DialogIntentType.END_WITHOUT_SAVE and intent.safe_to_advance:
            self._clear_pending_state(session_id)
            content = "好的，本次执行结果不会保存为个人空间能力。"
            self._record_assistant_message(
                session_id,
                content=content,
                status="completed",
                step_count=1,
                agent_name="P2-6C-review",
            )
            return self._chat_return(
                content,
                "success",
                session_id,
                run_id,
                {
                    "pending_state": "post_execution_review_cleared",
                    "dialog_intent": intent.model_dump(mode="json"),
                },
            )
        if intent.intent == DialogIntentType.SAVE and intent.safe_to_advance:
            return await self._save_post_execution_asset(
                session_id, run_id, pending, dialog_intent=intent
            )

        content = "请回复“保存”将这个能力加入个人空间，或说明希望如何调整；如果不需要保存，可以回复“结束”。"
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-6C-review",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {
                "pending_state": NaturalLanguagePendingStateType.POST_EXECUTION_REVIEW.value,
                "dialog_intent": intent.model_dump(mode="json"),
            },
            requires_input=True,
        )

    async def _save_post_execution_asset(
        self,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        candidate = pending.get("candidate") or {}
        metadata = pending.get("metadata") or {}
        if metadata.get("execution_status") == "failed":
            content = "本次执行未成功，不能保存为可复用能力。请先调整或重新执行成功后再保存。"
            self._record_assistant_message(
                session_id,
                content=content,
                status="waiting_input",
                step_count=1,
                agent_name="P2-6C-review",
            )
            return self._chat_return(
                content,
                "waiting_input",
                session_id,
                run_id,
                {
                    "pending_state": NaturalLanguagePendingStateType.POST_EXECUTION_REVIEW.value,
                    "save_blocked": {
                        "error_code": "EXECUTION_NOT_SUCCESSFUL",
                        "execution_status": metadata.get("execution_status"),
                    },
                    "dialog_intent": dialog_intent.model_dump(mode="json")
                    if dialog_intent
                    else {},
                },
                requires_input=True,
            )
        request = {
            "user_id": "default_user",
            "source_second_level_skill_id": candidate.get("second_level_skill_id")
            or metadata.get("second_level_skill_id"),
            "display_name": self._candidate_display_name(candidate),
            "description": self._candidate_description(candidate),
            "tags": self._candidate_tags(candidate),
            "source_run_id": metadata.get("source_run_id") or run_id,
            "assembly_run_id": self._candidate_assembly_run_id(candidate),
            "default_inputs": dict(pending.get("collected_inputs") or {}),
            "last_successful_inputs": dict(pending.get("collected_inputs") or {}),
        }
        result = save_second_level_skill_asset(request)
        payload = self._dump_model(result)
        if payload.get("status") == "failed":
            content = "保存到个人空间失败：" + json.dumps(payload, ensure_ascii=False)
            self._record_assistant_message(
                session_id,
                content=content,
                status="failed",
                step_count=1,
                agent_name="P2-6C-review",
            )
            return self._chat_return(
                content,
                "failed",
                session_id,
                run_id,
                {
                    "save_failure": payload,
                    "dialog_intent": dialog_intent.model_dump(mode="json")
                    if dialog_intent
                    else {},
                },
            )

        self._clear_pending_state(session_id)
        asset = payload.get("asset") or {}
        content = (
            "已保存到个人空间："
            + (asset.get("display_name") or request["display_name"])
            + f"（asset_id: {asset.get('asset_id', '')}）。"
        )
        self._record_assistant_message(
            session_id,
            content=content,
            status="completed",
            step_count=1,
            agent_name="P2-6C-review",
        )
        return self._chat_return(
            content,
            "success",
            session_id,
            run_id,
            {
                "personal_asset": asset,
                "rendered_execution": metadata.get("rendered_execution") or {},
                "dialog_intent": dialog_intent.model_dump(mode="json")
                if dialog_intent
                else {},
            },
        )

    async def _start_post_execution_adjustment(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        candidate = pending.get("candidate") or {}
        metadata = pending.get("metadata") or {}
        original = pending.get("original_user_input") or ""
        inputs = pending.get("collected_inputs") or {}
        execution_summary = metadata.get("execution_summary") or {}
        validation_inputs = self._adjustment_validation_inputs(
            original, prompt, inputs
        )
        user_need = "\n".join(
            [
                f"原始需求：{original}",
                f"原候选能力：{self._candidate_display_name(candidate)}",
                "已确认输入：" + json.dumps(inputs, ensure_ascii=False),
                "上次执行摘要：" + json.dumps(execution_summary, ensure_ascii=False),
                f"用户调整要求：{prompt.strip()}",
            ]
        )
        request = {
            "user_need": user_need,
            "user_id": "default_user",
            "validation_inputs": validation_inputs,
            "auto_save": False,
            "allow_local_search": True,
            "allow_remote_search": False,
            "allow_create_fallback": True,
            "max_first_level_skills": self._max_first_level_skills_for_need(
                original + " " + prompt
            ),
            "source_run_id": run_id,
        }
        result = await auto_compose_second_level_skill(request)
        payload = self._dump_model(result)
        if payload.get("status") == "failed":
            content = "调整候选生成失败：" + json.dumps(payload, ensure_ascii=False)
            self._record_assistant_message(
                session_id,
                content=content,
                status="failed",
                step_count=1,
                agent_name="P2-6C-adjustment",
            )
            return self._chat_return(
                content,
                "failed",
                session_id,
                run_id,
                {"adjustment_failure": payload},
            )

        definition = payload.get("definition") or {}
        plan = payload.get("plan") or {}
        required_inputs = (
            definition.get("input_contract", {}).get("required")
            if isinstance(definition.get("input_contract"), dict)
            else []
        ) or ["query"]
        adjusted_candidate = {
            "candidate_id": definition.get("second_level_skill_id", ""),
            "source": "auto_composed",
            "score": 1.0,
            "match_reasons": ["Generated from post-execution adjustment request."],
            "why_suitable": plan.get("rationale")
            or "已根据你的调整要求生成新的候选能力。",
            "required_inputs": required_inputs,
            "capability_summary": {
                "name": definition.get("name") or "调整后的候选能力",
                "description": definition.get("description", ""),
            },
            "input_output_summary": {},
            "second_level_skill_id": definition.get("second_level_skill_id", ""),
            "definition": definition,
            "auto_composition": payload,
            "adjustment_note": prompt.strip(),
            "confirmation": {
                "status": "pending_confirmation",
                "reason": "Adjusted candidate requires user confirmation before execution.",
                "required_inputs": required_inputs,
                "next_phase": "P2-6B",
            },
        }
        presentation = self._candidate_presentation(adjusted_candidate)
        adjusted_candidate["presentation"] = presentation.model_dump(mode="json")
        next_pending = NaturalLanguagePendingState(
            state_type=NaturalLanguagePendingStateType.CANDIDATE_CONFIRMATION,
            original_user_input=original,
            route_result={
                "status": "confirmation_required",
                "route_type": "second_level_route",
                "next_action": "confirm_second_level_candidate",
            },
            candidate=adjusted_candidate,
            collected_inputs={
                key: value
                for key, value in validation_inputs.items()
                if key in required_inputs
            },
            missing_inputs=list(required_inputs),
            metadata={
                "pending_state": "candidate_confirmation",
                "adjustment_from": metadata.get("second_level_skill_id")
                or candidate.get("second_level_skill_id"),
                "adjustment_note": prompt.strip(),
                "adjustment_context": user_need,
                "candidate_presentation": presentation.model_dump(mode="json"),
                "rendered_execution": metadata.get("rendered_execution") or {},
                "dialog_intent": dialog_intent.model_dump(mode="json")
                if dialog_intent
                else {},
            },
        )
        self._save_pending_state(session_id, next_pending)
        content = (
            "我已根据你的调整要求生成新的候选能力："
            + (definition.get("name") or adjusted_candidate["candidate_id"])
            + "。"
            + self._format_candidate_presentation(presentation)
            + "\n请确认是否使用这个调整后的候选。"
        )
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-6C-adjustment",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {
                "pending_state": "candidate_confirmation",
                "adjustment_candidate": adjusted_candidate,
                "candidate_presentation": presentation.model_dump(mode="json"),
                "dialog_intent": dialog_intent.model_dump(mode="json")
                if dialog_intent
                else {},
            },
            requires_input=True,
        )

    async def _start_candidate_rejection_auto_compose(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        original = pending.get("original_user_input") or prompt
        user_need = (
            original
            + "\n用户拒绝现有候选并要求继续补齐完整方案："
            + prompt.strip()
        )
        request = {
            "user_need": user_need,
            "user_id": "default_user",
            "validation_inputs": self._adjustment_validation_inputs(original, prompt, {}),
            "auto_save": False,
            "allow_local_search": True,
            "allow_remote_search": True,
            "allow_create_fallback": True,
            "max_first_level_skills": self._max_first_level_skills_for_need(user_need),
            "source_run_id": run_id,
        }
        result = await auto_compose_second_level_skill(request)
        return await self._handle_auto_compose_chat_result(
            session_id,
            run_id,
            result,
            original_user_input=original,
            fallback_reason="candidate_rejected_as_insufficient",
            dialog_intent=dialog_intent,
        )

    async def _continue_auto_compose_acquisition(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        intent = dialog_intent or await self._classify_dialog_intent(prompt, pending)
        metadata = pending.get("metadata") or {}
        continuation = dict(metadata.get("auto_compose_continuation") or {})
        request = dict(continuation.get("request") or {})
        pending_request = dict(continuation.get("pending_acquisition_request") or {})
        state_type = pending.get("state_type") or ""
        if intent.intent == DialogIntentType.REJECT_OR_CANCEL and intent.safe_to_advance:
            if state_type == NaturalLanguagePendingStateType.AUTO_COMPOSE_REMOTE_CONFIRMATION.value:
                pending_request["remote_confirmation"] = SkillAcquisitionRemoteConfirmation.REJECT.value
            else:
                pending_request["dependency_confirmation"] = SkillAcquisitionDependencyConfirmation.REJECT.value
        elif intent.intent == DialogIntentType.CONFIRM_EXECUTION and intent.safe_to_advance:
            if state_type == NaturalLanguagePendingStateType.AUTO_COMPOSE_REMOTE_CONFIRMATION.value:
                pending_request["remote_confirmation"] = SkillAcquisitionRemoteConfirmation.CONFIRM.value
                pending_result = continuation.get("pending_acquisition_result") or {}
                pending_candidate = pending_result.get("pending_remote_candidate") or {}
                source_type = pending_candidate.get("source_type") or pending_result.get("source_type")
                source_ref = pending_candidate.get("source_ref") or pending_result.get("source_ref")
                if source_type:
                    pending_request["confirmed_source_type"] = source_type
                if source_ref:
                    pending_request["confirmed_source_ref"] = source_ref
            else:
                pending_request["dependency_confirmation"] = SkillAcquisitionDependencyConfirmation.CONFIRM.value
                pending_result = continuation.get("pending_acquisition_result") or {}
                pending_plan = pending_result.get("pending_dependency_plan") or {}
                if pending_plan:
                    pending_request.setdefault(
                        "confirmed_dependency_plan_id", pending_plan.get("plan_id")
                    )
                    pending_request.setdefault("confirmed_skill_id", pending_plan.get("skill_id"))
        else:
            return self._continue_waiting_for_explicit_acquisition_confirmation(
                session_id,
                run_id,
                pending,
                "继续自动创建完整方案前，需要明确确认远程能力或依赖操作。请回复确认/取消。",
                dialog_intent=intent,
            )
        continuation["pending_acquisition_request"] = pending_request
        request["continuation"] = continuation
        request.setdefault("source_run_id", run_id)
        result = await auto_compose_second_level_skill(request)
        return await self._handle_auto_compose_chat_result(
            session_id,
            run_id,
            result,
            original_user_input=pending.get("original_user_input") or "",
            fallback_reason="auto_compose_confirmation_resumed",
            dialog_intent=intent,
        )

    async def _handle_auto_compose_capability_choice(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        metadata = pending.get("metadata") or {}
        gap = metadata.get("recoverable_capability_gap") or {}
        if dialog_intent and dialog_intent.intent == DialogIntentType.REJECT_OR_CANCEL and dialog_intent.safe_to_advance:
            self._clear_pending_state(session_id)
            content = "已取消继续创建完整方案。"
            self._record_assistant_message(
                session_id,
                content=content,
                status="completed",
                step_count=1,
                agent_name="P2-8-auto-compose",
            )
            return self._chat_return(
                content,
                "success",
                session_id,
                run_id,
                {
                    "pending_state": "cancelled",
                    "recoverable_capability_gap": gap,
                    "dialog_intent": dialog_intent.model_dump(mode="json"),
                },
            )
        choice = await self._map_recovery_option(
            prompt=prompt,
            pending=pending,
            allowed_options=["remote_search", "degrade_continue", "cancel"],
            failure_evidence=gap,
        )
        selected = str(choice.get("recovery_option") or "")
        if selected == "cancel":
            self._clear_pending_state(session_id)
            content = "已取消继续创建完整方案。"
            self._record_assistant_message(
                session_id,
                content=content,
                status="completed",
                step_count=1,
                agent_name="P2-8-auto-compose",
            )
            return self._chat_return(
                content,
                "success",
                session_id,
                run_id,
                {
                    "pending_state": "cancelled",
                    "recoverable_capability_gap": gap,
                    "recovery_policy_evidence": choice.get("policy_evidence") or {},
                },
            )
        if selected == "degrade_continue":
            self._clear_pending_state(session_id)
            content = "已选择先用已覆盖能力生成基础方案；缺失能力未被 mock 或不匹配能力替代。"
            self._record_assistant_message(
                session_id,
                content=content,
                status="completed",
                step_count=1,
                agent_name="P2-8-auto-compose",
            )
            return self._chat_return(
                content,
                "success",
                session_id,
                run_id,
                {
                    "degraded": True,
                    "recoverable_capability_gap": gap,
                    "policy_evidence": gap.get("policy_evidence") or {},
                    "recovery_policy_evidence": choice.get("policy_evidence") or {},
                    "dialog_intent": dialog_intent.model_dump(mode="json")
                    if dialog_intent
                    else {},
                },
            )
        if selected == "remote_search":
            original = pending.get("original_user_input") or prompt
            request = {
                "user_need": original,
                "user_id": "default_user",
                "validation_inputs": self._adjustment_validation_inputs(original, "", {}),
                "auto_save": False,
                "allow_local_search": True,
                "allow_remote_search": True,
                "allow_create_fallback": True,
                "max_first_level_skills": self._max_first_level_skills_for_need(original),
                "source_run_id": run_id,
            }
            result = await auto_compose_second_level_skill(request)
            return await self._handle_auto_compose_chat_result(
                session_id,
                run_id,
                result,
                original_user_input=original,
                fallback_reason="remote_search_requested_for_missing_capability",
                dialog_intent=dialog_intent,
                extra_metadata={
                    "recoverable_capability_gap": gap,
                    "remote_search_requested": True,
                    "recovery_policy_evidence": choice.get("policy_evidence") or {},
                },
            )
        self._save_pending_state(session_id, pending)
        content = "请选择：继续远程查找缺失能力、先用已有能力生成基础方案，或取消。"
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-8-auto-compose",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {
                "pending_state": NaturalLanguagePendingStateType.AUTO_COMPOSE_CAPABILITY_CHOICE.value,
                "recoverable_capability_gap": gap,
                "policy_evidence": gap.get("policy_evidence") or {},
            },
            requires_input=True,
        )

    def _execution_recovery_pending_return(
        self,
        *,
        session_id: str,
        run_id: str,
        content: str,
        original_user_input: str,
        failure_evidence: dict[str, Any],
        confirmed_inputs: dict[str, Any],
        metadata: dict[str, Any],
        skill_id: str = "",
        candidate: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        options = self._execution_recovery_options(
            str(failure_evidence.get("failure_type") or failure_evidence.get("error_code") or "")
        )
        pending = NaturalLanguagePendingState(
            state_type=NaturalLanguagePendingStateType.EXECUTION_RECOVERY_CHOICE,
            original_user_input=original_user_input,
            candidate=candidate or {},
            collected_inputs=confirmed_inputs,
            metadata={
                **metadata,
                "pending_state": NaturalLanguagePendingStateType.EXECUTION_RECOVERY_CHOICE.value,
                "skill_id": skill_id,
                "failure_evidence": failure_evidence,
                "recovery_options": options,
            },
        )
        self._save_pending_state(session_id, pending)
        readable = content or self._render_failure_response(failure_evidence)
        self._record_assistant_message(
            session_id,
            content=readable,
            status="waiting_input",
            step_count=1,
            agent_name="P2-11-recovery",
        )
        return self._chat_return(
            readable,
            "waiting_input",
            session_id,
            run_id,
            {
                **metadata,
                "pending_state": NaturalLanguagePendingStateType.EXECUTION_RECOVERY_CHOICE.value,
                "failure_evidence": failure_evidence,
                "recovery_options": options,
            },
            requires_input=True,
        )

    async def _handle_execution_recovery_choice(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        if dialog_intent and dialog_intent.intent == DialogIntentType.REJECT_OR_CANCEL and dialog_intent.safe_to_advance:
            self._clear_pending_state(session_id)
            content = "已取消本次恢复操作。"
            self._record_assistant_message(
                session_id,
                content=content,
                status="completed",
                step_count=1,
                agent_name="P2-11-recovery",
            )
            return self._chat_return(
                content,
                "success",
                session_id,
                run_id,
                {"pending_state": "cancelled", "dialog_intent": dialog_intent.model_dump(mode="json")},
            )
        metadata = pending.get("metadata") or {}
        failure_evidence = dict(metadata.get("failure_evidence") or {})
        allowed_options = list(metadata.get("recovery_options") or [])
        choice = await self._map_recovery_option(
            prompt=prompt,
            pending=pending,
            allowed_options=allowed_options,
            failure_evidence=failure_evidence,
        )
        selected = str(choice.get("recovery_option") or "")
        next_pending = dict(pending)
        next_pending["metadata"] = {
            **(pending.get("metadata") or {}),
            "selected_recovery_option": selected,
            "recovery_policy_evidence": choice.get("policy_evidence") or {},
            "dialog_intent": dialog_intent.model_dump(mode="json") if dialog_intent else {},
        }
        self._save_pending_state(session_id, next_pending)
        content = (
            f"已记录恢复选择：{selected}。"
            if selected
            else "请说明要继续等待、重试、换能力、远程搜索、降级继续，还是取消。"
        )
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-11-recovery",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {
                "pending_state": NaturalLanguagePendingStateType.EXECUTION_RECOVERY_CHOICE.value,
                "selected_recovery_option": selected,
                "dialog_intent": dialog_intent.model_dump(mode="json") if dialog_intent else {},
            },
            requires_input=True,
        )

    @staticmethod
    def _execution_recovery_options(failure_type: str) -> list[str]:
        base = ["retry", "cancel"]
        if "timeout" in failure_type:
            return ["wait", "retry", "switch_capability", "remote_search", "degrade_continue", "cancel"]
        if "capability" in failure_type or "dependency" in failure_type:
            return ["remote_search", "degrade_continue", "cancel"]
        return [*base, "switch_capability", "remote_search", "degrade_continue"]

    async def _map_recovery_option(
        self,
        *,
        prompt: str,
        pending: dict[str, Any],
        allowed_options: list[str],
        failure_evidence: dict[str, Any],
    ) -> dict[str, Any]:
        allowed = [item for item in allowed_options if item]
        decision = await policy_service.normalize_arguments(
            PolicyContext(
                policy_task=PolicyTask.TOOL_ARGUMENTS,
                user_text=prompt,
                original_user_input=pending.get("original_user_input") or "",
                pending_state=pending,
                known_inputs={},
                required_inputs=["recovery_option"],
                tool_context={
                    "allowed_fields": ["recovery_option"],
                    "allowed_values": {"recovery_option": allowed},
                    "failure_evidence": failure_evidence,
                    "instruction": (
                        "Map the user's recovery reply to exactly one allowed recovery_option. "
                        "Return empty normalized_inputs when the reply is ambiguous."
                    ),
                },
                risk_level=PolicyRisk.MEDIUM,
            ),
            fallback_inputs={},
        )
        option = str(decision.normalized_inputs.get("recovery_option") or "")
        if option not in allowed:
            option = ""
        return {
            "recovery_option": option,
            "policy_evidence": policy_service.evidence(decision),
        }

    @staticmethod
    def _render_failure_response(failure: dict[str, Any]) -> str:
        reason = (
            failure.get("message")
            or failure.get("summary")
            or failure.get("error")
            or failure.get("error_code")
            or "执行没有返回可用结果"
        )
        failure_type = failure.get("failure_type") or failure.get("error_code") or "execution_failed"
        options = "、".join(ChatAgentRuntime._execution_recovery_options(str(failure_type)))
        return (
            f"执行没有完成：{reason}。影响：当前结果未作为成功保存或触发。"
            f"你可以选择：{options}。"
        )

    async def _auto_compose_missing_input_pending(
        self,
        *,
        session_id: str,
        run_id: str,
        payload: dict[str, Any],
        original_user_input: str,
        fallback_reason: str,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any] | None:
        if payload.get("error_code") != "SECOND_LEVEL_INPUT_MISMATCH":
            return None
        if payload.get("stage") != "execution_validation_failed":
            return None
        definition = payload.get("definition") or {}
        if not definition:
            return None
        required_inputs = (
            definition.get("input_contract", {}).get("required")
            if isinstance(definition.get("input_contract"), dict)
            else []
        ) or ["query"]
        candidate = self._auto_composed_candidate_payload(
            definition=definition,
            payload=payload,
            required_inputs=required_inputs,
            why="已创建候选，但执行前还需要补齐输入。",
        )
        extraction = await self._extract_parameters(
            pending={"original_user_input": original_user_input, "candidate": candidate},
            current_reply="",
            required=required_inputs,
            dialog_intent=None,
        )
        values = dict(extraction.values)
        missing = [key for key in required_inputs if not values.get(key)]
        if not missing:
            return await self._return_auto_composed_candidate_confirmation(
                session_id=session_id,
                run_id=run_id,
                candidate=candidate,
                original_user_input=original_user_input,
                fallback_reason=fallback_reason,
                dialog_intent=dialog_intent,
                collected_inputs=values,
            )
        next_pending = NaturalLanguagePendingState(
            state_type=NaturalLanguagePendingStateType.INPUT_COMPLETION,
            original_user_input=original_user_input,
            candidate=candidate,
            collected_inputs=values,
            missing_inputs=missing,
            metadata={
                "pending_state": "input_completion",
                "fallback_reason": fallback_reason,
                "auto_compose_validation_failure": payload,
                "parameter_extraction": extraction.model_dump(mode="json"),
                "dialog_intent": dialog_intent.model_dump(mode="json")
                if dialog_intent
                else {},
            },
        )
        self._save_pending_state(session_id, next_pending)
        content = "候选已生成，还需要补充这些参数后才能继续执行：" + "、".join(missing) + "。"
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-8-auto-compose",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {
                "pending_state": "input_completion",
                "missing_inputs": missing,
                "collected_inputs": values,
                "auto_compose_failure": payload,
            },
            requires_input=True,
        )

    async def _handle_auto_compose_chat_result(
        self,
        session_id: str,
        run_id: str,
        result: Any,
        *,
        original_user_input: str,
        fallback_reason: str,
        dialog_intent: DialogIntentDecision | None = None,
        extra_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        extra_metadata = dict(extra_metadata or {})
        payload = self._dump_model(result)
        if payload.get("status") == "failed":
            recoverable_inputs = await self._auto_compose_missing_input_pending(
                session_id=session_id,
                run_id=run_id,
                payload=payload,
                original_user_input=original_user_input,
                fallback_reason=fallback_reason,
                dialog_intent=dialog_intent,
            )
            if recoverable_inputs is not None:
                return recoverable_inputs
            continuation = (payload.get("details") or {}).get("continuation") or {}
            pending_result = continuation.get("pending_acquisition_result") or {}
            status = continuation.get("pending_acquisition_status") or ""
            if continuation and status in {
                SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED.value,
                SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED.value,
            }:
                pending_type = (
                    NaturalLanguagePendingStateType.AUTO_COMPOSE_REMOTE_CONFIRMATION
                    if status == SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED.value
                    else NaturalLanguagePendingStateType.AUTO_COMPOSE_DEPENDENCY_CONFIRMATION
                )
                pending = NaturalLanguagePendingState(
                    state_type=pending_type,
                    original_user_input=original_user_input,
                    metadata={
                        "auto_compose_continuation": continuation,
                        "auto_compose_failure": payload,
                        "fallback_reason": fallback_reason,
                        **extra_metadata,
                    },
                )
                self._save_pending_state(session_id, pending)
                candidate = pending_result.get("pending_remote_candidate") or {}
                dep = pending_result.get("pending_dependency_plan") or {}
                if pending_type == NaturalLanguagePendingStateType.AUTO_COMPOSE_REMOTE_CONFIRMATION:
                    content = (
                        "继续创建完整方案需要确认安装远程一级能力："
                        + str(candidate.get("name") or candidate.get("source_ref") or "")
                        + "。确认后才会下载或安装。"
                    )
                else:
                    content = (
                        "继续创建完整方案需要确认安装依赖："
                        + "、".join(dep.get("dependencies") or [])
                        + "。确认后才会继续。"
                    )
                self._record_assistant_message(
                    session_id,
                    content=content,
                    status="waiting_input",
                    step_count=1,
                    agent_name="P2-8-auto-compose",
                )
                return self._chat_return(
                    content,
                    "waiting_input",
                    session_id,
                    run_id,
                    {
                        "pending_state": pending_type.value,
                        "auto_compose_continuation": continuation,
                        **extra_metadata,
                        "dialog_intent": dialog_intent.model_dump(mode="json")
                        if dialog_intent
                        else {},
                    },
                    requires_input=True,
                )
            recoverable_gap = await self._auto_compose_missing_capability_choice_pending(
                session_id=session_id,
                run_id=run_id,
                payload=payload,
                original_user_input=original_user_input,
                fallback_reason=fallback_reason,
                dialog_intent=dialog_intent,
            )
            if recoverable_gap is not None:
                return recoverable_gap
            if payload.get("recoverable"):
                failure = {
                    "failure_type": str(payload.get("stage") or "auto_compose_failure"),
                    "error_code": str(payload.get("error_code") or "AUTO_COMPOSE_FAILED"),
                    "message": str(
                        payload.get("message")
                        or "自动创建候选时遇到可恢复失败。"
                    ),
                    "recoverable": True,
                    "details": payload.get("details") or {},
                }
                return self._execution_recovery_pending_return(
                    session_id=session_id,
                    run_id=run_id,
                    content=self._render_failure_response(failure),
                    original_user_input=original_user_input,
                    failure_evidence=failure,
                    confirmed_inputs={},
                    metadata={
                        "auto_compose_failure": payload,
                        "fallback_reason": fallback_reason,
                        **extra_metadata,
                    },
                )
            content = "自动创建完整候选失败：" + json.dumps(payload, ensure_ascii=False)
            self._record_assistant_message(
                session_id,
                content=content,
                status="failed",
                step_count=1,
                agent_name="P2-8-auto-compose",
            )
            return self._chat_return(
                content,
                "failed",
                session_id,
                run_id,
                {"auto_compose_failure": payload},
            )

        definition = payload.get("definition") or {}
        plan = payload.get("plan") or {}
        required_inputs = (
            definition.get("input_contract", {}).get("required")
            if isinstance(definition.get("input_contract"), dict)
            else []
        ) or ["query"]
        candidate = self._auto_composed_candidate_payload(
            definition=definition,
            payload=payload,
            required_inputs=required_inputs,
            why=plan.get("rationale") or "已补齐为更完整的可复用候选能力。",
        )
        return await self._return_auto_composed_candidate_confirmation(
            session_id=session_id,
            run_id=run_id,
            candidate=candidate,
            original_user_input=original_user_input,
            fallback_reason=fallback_reason,
            dialog_intent=dialog_intent,
            collected_inputs={},
        )

    def _auto_composed_candidate_payload(
        self,
        *,
        definition: dict[str, Any],
        payload: dict[str, Any],
        required_inputs: list[str],
        why: str,
    ) -> dict[str, Any]:
        return {
            "candidate_id": definition.get("second_level_skill_id", ""),
            "source": "auto_composed",
            "score": 1.0,
            "match_reasons": ["Generated after insufficient local candidate rejection."],
            "why_suitable": why,
            "required_inputs": required_inputs,
            "capability_summary": {
                "name": definition.get("name") or "完整候选能力",
                "description": definition.get("description", ""),
                "first_level_refs": definition.get("first_level_skill_refs") or [],
            },
            "capability_coverage": {},
            "input_output_summary": {},
            "second_level_skill_id": definition.get("second_level_skill_id", ""),
            "definition": definition,
            "auto_composition": payload,
            "confirmation": {
                "status": "pending_confirmation",
                "reason": "Auto-composed candidate requires user confirmation before execution.",
                "required_inputs": required_inputs,
                "next_phase": "P2-6B",
            },
        }

    async def _return_auto_composed_candidate_confirmation(
        self,
        *,
        session_id: str,
        run_id: str,
        candidate: dict[str, Any],
        original_user_input: str,
        fallback_reason: str,
        dialog_intent: DialogIntentDecision | None = None,
        collected_inputs: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        presentation = self._candidate_presentation(candidate)
        candidate["presentation"] = presentation.model_dump(mode="json")
        required_inputs = list(candidate.get("required_inputs") or ["query"])
        values = dict(collected_inputs or {})
        missing = [key for key in required_inputs if not values.get(key)]
        next_pending = NaturalLanguagePendingState(
            state_type=NaturalLanguagePendingStateType.CANDIDATE_CONFIRMATION,
            original_user_input=original_user_input,
            route_result={
                "status": "confirmation_required",
                "route_type": "second_level_route",
                "next_action": "confirm_second_level_candidate",
            },
            candidate=candidate,
            collected_inputs=values,
            missing_inputs=missing or required_inputs,
            metadata={
                "pending_state": "candidate_confirmation",
                "fallback_reason": fallback_reason,
                "candidate_presentation": presentation.model_dump(mode="json"),
                "dialog_intent": dialog_intent.model_dump(mode="json")
                if dialog_intent
                else {},
            },
        )
        self._save_pending_state(session_id, next_pending)
        definition = candidate.get("definition") or {}
        content = (
            "我已继续创建一个更完整的候选能力："
            + (definition.get("name") or candidate.get("candidate_id", ""))
            + "。"
            + self._format_candidate_presentation(presentation)
            + "\n请确认是否使用这个候选。"
        )
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-8-auto-compose",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {
                "pending_state": "candidate_confirmation",
                "auto_composed_candidate": candidate,
                "candidate_presentation": presentation.model_dump(mode="json"),
            },
            requires_input=True,
        )

    async def _start_first_level_acquisition(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        metadata: dict[str, Any],
    ) -> dict[str, Any]:
        verification_inputs, policy_evidence = await self._normalize_first_level_inputs(
            prompt=prompt,
            fallback_inputs={"query": prompt},
            manifest={},
        )
        result = await acquire_first_level_skill(
            {
                "query": prompt,
                "allow_local_search": True,
                "allow_remote_search": True,
                "allow_create_fallback": True,
                "verification_inputs": verification_inputs,
            }
        )
        return await self._finish_acquisition_result(
            prompt,
            session_id,
            run_id,
            result,
            {**metadata, "policy_evidence": policy_evidence},
        )

    async def _normalize_first_level_inputs(
        self,
        *,
        prompt: str,
        fallback_inputs: dict[str, Any],
        manifest: dict[str, Any],
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        input_schema = manifest.get("input_schema") if isinstance(manifest, dict) else {}
        explicit_required = manifest.get("required_inputs") if isinstance(manifest, dict) else None
        if isinstance(explicit_required, list) and explicit_required:
            required = [str(item) for item in explicit_required if str(item or "").strip()]
        elif isinstance(input_schema, dict) and isinstance(input_schema.get("required"), list):
            required = [
                str(item)
                for item in input_schema.get("required") or []
                if str(item or "").strip()
            ]
        elif isinstance(input_schema, dict) and "query" in input_schema:
            required = ["query"]
        else:
            required = list(input_schema.keys()) if isinstance(input_schema, dict) and input_schema else ["query"]
        provider_schema = manifest.get("provider_config_schema") if isinstance(manifest, dict) else {}
        resolver_targets = {
            str(field)
            for resolver in (manifest.get("resolvers") or [])
            if isinstance(resolver, dict)
            for field in (resolver.get("target_fields") or [])
            if str(field or "").strip()
        }
        if isinstance(provider_schema, dict):
            provider_required = [
                item for item in required_paths(provider_schema) if item not in resolver_targets
            ]
            required = list(dict.fromkeys([*required, *provider_required]))
        contract_fields = self._provider_passthrough_fields(
            manifest=manifest,
            allowed_fields=[],
        )
        allowed = list(
            dict.fromkeys(
                [
                    *required,
                    *fallback_inputs.keys(),
                    *contract_fields,
                    "query",
                ]
            )
        )
        decision = await policy_service.normalize_arguments(
            PolicyContext(
                policy_task=PolicyTask.SKILL_INPUTS,
                user_text=prompt,
                original_user_input=prompt,
                known_inputs=fallback_inputs,
                required_inputs=required,
                skill_context={
                    "skill_id": manifest.get("skill_id", ""),
                    "skill_name": manifest.get("name", ""),
                    "skill_description": manifest.get("description", ""),
                    "input_schema": input_schema or {},
                    "platform": manifest.get("platform", ""),
                    "category": manifest.get("category", ""),
                },
                tool_context={
                    "allowed_fields": allowed,
                    "schema_contract": {
                        "input_schema": input_schema or {},
                        "provider_config_schema": provider_schema or {},
                        "resolver_target_fields": sorted(resolver_targets),
                    },
                },
                risk_level=PolicyRisk.MEDIUM,
            ),
            fallback_inputs=fallback_inputs,
        )
        normalized = dict(fallback_inputs)
        for key, value in (decision.normalized_inputs or {}).items():
            if key in allowed and value not in (None, ""):
                normalized[key] = value
        provider_config = {
            key: value
            for key, value in (decision.provider_config or {}).items()
            if value not in (None, "")
        }
        if provider_config:
            normalized["adapter_config"] = {
                **dict(normalized.get("adapter_config") or {}),
                **provider_config,
            }
        normalized = apply_provider_mappings(normalized, provider_schema or {})
        timeout_seconds, timeout_source = self._execution_timeout_policy(manifest)
        adapter_config = dict(normalized.get("adapter_config") or {})
        for key in self._provider_passthrough_fields(manifest=manifest, allowed_fields=allowed):
            if normalized.get(key) not in (None, "") and adapter_config.get(key) in (None, ""):
                adapter_config[key] = normalized[key]
        if adapter_config.get("timeout") in (None, ""):
            adapter_config["timeout"] = timeout_seconds
        normalized["adapter_config"] = adapter_config
        resolver_evidence: list[dict[str, Any]] = []
        resolver_errors: list[dict[str, Any]] = []
        resolvers = manifest.get("resolvers") if isinstance(manifest, dict) else []
        if isinstance(resolvers, list) and resolvers:
            normalized, resolver_evidence, resolver_errors = await apply_resolvers(
                inputs=normalized,
                manifest=manifest,
            )
            normalized = apply_provider_mappings(normalized, provider_schema or {})
        evidence = policy_service.evidence(decision)
        if resolver_evidence:
            evidence["resolver_evidence"] = resolver_evidence
            evidence["provider_config"] = dict(normalized.get("adapter_config") or {})
        else:
            evidence["provider_config"] = dict(normalized.get("adapter_config") or {})
        evidence["execution_timeout"] = {
            "timeout_seconds": timeout_seconds,
            "source": timeout_source,
            "priority": [
                "per_step_execution_policy",
                "skill_manifest_execution_policy",
                "provider_adapter_default",
                "global_default",
            ],
        }
        if resolver_errors:
            evidence["safety_blocks"] = [
                *(evidence.get("safety_blocks") or []),
                *[
                    {
                        "code": item.get("error_code") or "resolver_failed",
                        "message": item.get("message") or "Resolver failed.",
                        "recoverable": True,
                    }
                    for item in resolver_errors
                ],
            ]
        return normalized, evidence

    async def _execute_acquired_first_level_skill(
        self,
        *,
        prompt: str,
        run_id: str,
        acquisition_payload: dict[str, Any],
        policy_evidence: dict[str, Any],
    ) -> tuple[bool, str, dict[str, Any]]:
        manifest = acquisition_payload.get("manifest") or {}
        skill_id = acquisition_payload.get("skill_id") or manifest.get("skill_id") or ""
        if not skill_id:
            return False, "Runnable acquisition did not include a skill_id.", {
                "status": "failed",
                "error_code": "missing_skill_id",
                "policy_evidence": policy_evidence,
            }
        inputs, execution_policy_evidence = await self._normalize_first_level_inputs(
            prompt=prompt,
            fallback_inputs={"query": prompt},
            manifest=manifest,
        )
        resolver_blocks = [
            item
            for item in (execution_policy_evidence.get("safety_blocks") or [])
            if str(item.get("code") or "").startswith("geo_")
            or str(item.get("code") or "").startswith("resolver")
        ]
        if resolver_blocks:
            failure = {
                "failure_type": "resolver_ambiguous",
                "error_code": resolver_blocks[0].get("code") or "resolver_failed",
                "message": resolver_blocks[0].get("message") or "地点解析不确定。",
                "recoverable": True,
                "resolver_evidence": execution_policy_evidence.get("resolver_evidence") or [],
            }
            return False, self._render_failure_response(failure), {
                "status": "failed",
                "skill_id": skill_id,
                "inputs": inputs,
                "policy_evidence": execution_policy_evidence or policy_evidence,
                "error_code": failure["error_code"],
                "failure_evidence": failure,
                "recoverable": True,
                "recovery_options": self._execution_recovery_options(failure["failure_type"]),
                "rendered_execution": {},
                "provider_failure": failure,
            }
        missing_required_blocks = [
            item
            for item in (execution_policy_evidence.get("safety_blocks") or [])
            if item.get("code") == "missing_required_input"
        ]
        if missing_required_blocks:
            failure = {
                "failure_type": "missing_required_input",
                "error_code": "first_level_missing_required_input",
                "message": missing_required_blocks[0].get("message")
                or "能力执行缺少 contract 要求的输入。",
                "recoverable": True,
                "missing_inputs": [
                    item.get("field")
                    for item in missing_required_blocks
                    if item.get("field")
                ],
            }
            return False, self._render_failure_response(failure), {
                "status": "failed",
                "skill_id": skill_id,
                "inputs": inputs,
                "policy_evidence": execution_policy_evidence or policy_evidence,
                "error_code": failure["error_code"],
                "failure_evidence": failure,
                "recoverable": True,
                "recovery_options": self._execution_recovery_options(failure["failure_type"]),
                "rendered_execution": {},
                "provider_failure": failure,
            }
        skill_engine = SkillEngineExecuteTool()
        skill_engine.bind_tool_collection(ToolCollection(DataIngestFetchTool(), CommandExecute()))
        timeout_seconds, timeout_source = self._execution_timeout_policy(manifest)
        try:
            tool_result = await asyncio.wait_for(
                skill_engine.execute(
                    skill_id=skill_id,
                    inputs=inputs,
                    run_id=f"{run_id}_first_level",
                ),
                timeout=timeout_seconds,
            )
        except asyncio.TimeoutError:
            failure = {
                "failure_type": "provider_timeout",
                "error_code": "first_level_execution_timeout",
                "message": f"一级能力执行超过 {timeout_seconds:.0f} 秒仍未完成。",
                "recoverable": True,
                "timeout_seconds": timeout_seconds,
                "timeout_source": timeout_source,
            }
            return False, self._render_failure_response(failure), {
                "status": "failed",
                "skill_id": skill_id,
                "inputs": inputs,
                "policy_evidence": execution_policy_evidence or policy_evidence,
                "error_code": failure["error_code"],
                "failure_evidence": failure,
                "recoverable": True,
                "recovery_options": self._execution_recovery_options(failure["failure_type"]),
                "rendered_execution": {},
                "provider_failure": failure,
            }
        except Exception as exc:
            failure = {
                "failure_type": "provider_failure",
                "error_code": "first_level_execution_exception",
                "message": str(exc),
                "recoverable": True,
            }
            return False, f"一级能力执行失败：{exc}", {
                "status": "failed",
                "skill_id": skill_id,
                "inputs": inputs,
                "policy_evidence": execution_policy_evidence or policy_evidence,
                "error_code": failure["error_code"],
                "error": str(exc),
                "failure_evidence": failure,
                "recoverable": True,
                "recovery_options": self._execution_recovery_options(failure["failure_type"]),
                "rendered_execution": {},
                "provider_failure": failure,
            }
        report = self._json_dict(getattr(tool_result, "output", None))
        if not report and getattr(tool_result, "error", None):
            report = self._json_dict(getattr(tool_result, "error", ""))
        execution_summary = self._first_level_execution_summary(report, tool_result)
        candidate = {
            "capability_summary": {
                "first_level_refs": [
                    {
                        "skill_id": skill_id,
                        "name": manifest.get("name", ""),
                        "platform": manifest.get("platform", ""),
                        "category": manifest.get("category", ""),
                        "source_type": manifest.get("source_type", "")
                        or acquisition_payload.get("source_type", ""),
                    }
                ]
            }
        }
        rendered = self._render_execution_result(
            original_user_request=prompt,
            candidate=candidate,
            inputs=inputs,
            execution_payload={
                "status": "completed" if tool_result.success else "failed",
                "run_id": report.get("run_id") or f"{run_id}_first_level",
                "skill_execution_report_path": report.get("result_path", ""),
            },
            execution_summary=execution_summary,
        )
        provider_failure = (
            {"error_code": item, "message": rendered.user_facing_answer}
            if any(
                item
                in {
                    "mock_provider_rejected",
                    "provider_error",
                    "provider_empty_result",
                    "mock data",
                }
                for item in (rendered.limitations or [])
            )
            else {}
        )
        metadata = {
            "status": "completed" if tool_result.success and not provider_failure else "failed",
            "skill_id": skill_id,
            "inputs": inputs,
            "policy_evidence": execution_policy_evidence or policy_evidence,
            "tool_result_status": getattr(tool_result, "status", ""),
            "report": report,
            "summary": execution_summary,
            "rendered_execution": rendered.model_dump(mode="json"),
            "provider_failure": provider_failure,
        }
        if not tool_result.success:
            failure = {
                "failure_type": "provider_failure",
                "error_code": getattr(tool_result, "error_code", "") or "first_level_execution_failed",
                "message": getattr(tool_result, "error_summary", None)
                or getattr(tool_result, "error", None)
                or "First-level Skill execution failed.",
                "recoverable": True,
                "tool_result_status": getattr(tool_result, "status", ""),
            }
            metadata.update(
                {
                    "failure_evidence": failure,
                    "recoverable": True,
                    "recovery_options": self._execution_recovery_options(failure["failure_type"]),
                    "provider_failure": failure,
                }
            )
            return False, self._render_failure_response(failure), metadata
        if provider_failure:
            metadata.update(
                {
                    "failure_evidence": provider_failure,
                    "recoverable": True,
                    "recovery_options": self._execution_recovery_options("provider_failure"),
                }
            )
            return False, rendered.user_facing_answer, metadata
        return True, rendered.user_facing_answer, metadata

    @staticmethod
    def _execution_timeout_seconds(manifest: dict[str, Any]) -> float:
        return ChatAgentRuntime._execution_timeout_policy(manifest)[0]

    @staticmethod
    def _provider_passthrough_fields(
        *,
        manifest: dict[str, Any],
        allowed_fields: list[str],
    ) -> list[str]:
        fields: list[str] = []

        def add(value: Any) -> None:
            text = str(value or "").strip()
            if text and text not in fields:
                fields.append(text)

        provider_schema = manifest.get("provider_config_schema") if isinstance(manifest, dict) else {}
        input_schema = manifest.get("input_schema") if isinstance(manifest, dict) else {}
        for key in schema_field_names(
            input_schema if isinstance(input_schema, dict) else {},
            provider_schema if isinstance(provider_schema, dict) else {},
        ):
            add(key)
        for resolver in manifest.get("resolvers") or []:
            if not isinstance(resolver, dict):
                continue
            for group_name in ("target_fields", "provider_fields"):
                values = resolver.get(group_name) or []
                if isinstance(values, dict):
                    values = values.keys()
                for key in values if isinstance(values, list) else []:
                    add(key)
        for key in allowed_fields:
            add(key)
        return fields

    @staticmethod
    def _execution_timeout_policy(manifest: dict[str, Any]) -> tuple[float, str]:
        policy = manifest.get("execution_policy") if isinstance(manifest, dict) else {}
        value = policy.get("timeout_seconds") if isinstance(policy, dict) else None
        try:
            if value not in (None, ""):
                return max(5.0, min(float(value), 3600.0)), "skill_manifest_execution_policy"
        except (TypeError, ValueError):
            pass
        return 60.0, "global_default"

    @staticmethod
    def _second_level_execution_timeout_policy(candidate: dict[str, Any]) -> tuple[float, str]:
        policy = candidate.get("execution_policy") if isinstance(candidate, dict) else {}
        if not isinstance(policy, dict):
            policy = {}
        value = policy.get("timeout_seconds")
        try:
            if value not in (None, ""):
                return max(5.0, min(float(value), 3600.0)), "candidate_execution_policy"
        except (TypeError, ValueError):
            pass
        return 300.0, "global_default"

    @staticmethod
    def _first_level_execution_summary(report: dict[str, Any], tool_result: Any) -> dict[str, Any]:
        steps = report.get("steps") if isinstance(report, dict) else []
        if not isinstance(steps, list):
            steps = []
        return {
            "success": bool(getattr(tool_result, "success", False)),
            "summary": report.get("summary", "") if isinstance(report, dict) else "",
            "first_level_results": [{"steps": steps}],
        }

    async def _continue_first_level_acquisition(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
    ) -> dict[str, Any]:
        acquisition_request = dict(pending.get("acquisition_request") or {})
        state_type = pending.get("state_type")
        intent = await self._classify_dialog_intent(prompt, pending)
        if state_type == NaturalLanguagePendingStateType.REMOTE_CONFIRMATION.value:
            if intent.intent == DialogIntentType.REJECT_OR_CANCEL and intent.safe_to_advance:
                acquisition_request["remote_confirmation"] = (
                    SkillAcquisitionRemoteConfirmation.REJECT.value
                )
            elif intent.intent == DialogIntentType.CONFIRM_EXECUTION and intent.safe_to_advance:
                acquisition_request["remote_confirmation"] = (
                    SkillAcquisitionRemoteConfirmation.CONFIRM.value
                )
            else:
                return self._continue_waiting_for_explicit_acquisition_confirmation(
                    session_id,
                    run_id,
                    pending,
                    "远程能力安装需要明确确认。请回复确认/取消。",
                    dialog_intent=intent,
                )
        else:
            if intent.intent == DialogIntentType.REJECT_OR_CANCEL and intent.safe_to_advance:
                acquisition_request["dependency_confirmation"] = (
                    SkillAcquisitionDependencyConfirmation.REJECT.value
                )
            elif intent.intent == DialogIntentType.CONFIRM_EXECUTION and intent.safe_to_advance:
                acquisition_request["dependency_confirmation"] = (
                    SkillAcquisitionDependencyConfirmation.CONFIRM.value
                )
            else:
                return self._continue_waiting_for_explicit_acquisition_confirmation(
                    session_id,
                    run_id,
                    pending,
                    "依赖安装需要明确确认。请回复确认/取消。",
                    dialog_intent=intent,
                )
        result = await acquire_first_level_skill(acquisition_request)
        return await self._finish_acquisition_result(
            acquisition_request.get("query", prompt),
            session_id,
            run_id,
            result,
            pending.get("metadata") or {},
        )

    def _continue_waiting_for_explicit_acquisition_confirmation(
        self,
        session_id: str,
        run_id: str,
        pending: dict[str, Any],
        content: str,
        *,
        dialog_intent: DialogIntentDecision | None = None,
    ) -> dict[str, Any]:
        state_type = pending.get("state_type") or ""
        self._save_pending_state(session_id, pending)
        self._record_assistant_message(
            session_id,
            content=content,
            status="waiting_input",
            step_count=1,
            agent_name="P2-6B-acquisition",
        )
        return self._chat_return(
            content,
            "waiting_input",
            session_id,
            run_id,
            {
                "pending_state": state_type,
                "confirmation_required": True,
                "no_execution_until_confirmed": True,
                "dialog_intent": dialog_intent.model_dump(mode="json")
                if dialog_intent
                else {},
            },
            requires_input=True,
        )

    async def _finish_acquisition_result(
        self,
        prompt: str,
        session_id: str,
        run_id: str,
        result: Any,
        metadata: dict[str, Any],
    ) -> dict[str, Any]:
        payload = self._dump_model(result)
        status = result.status
        if status == SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED:
            pending_candidate = payload.get("pending_remote_candidate") or {}
            pending = NaturalLanguagePendingState(
                state_type=NaturalLanguagePendingStateType.REMOTE_CONFIRMATION,
                original_user_input=prompt,
                acquisition_request={
                    "query": prompt,
                    "remote_confirmation": "none",
                    "confirmed_source_type": pending_candidate.get("source_type"),
                    "confirmed_source_ref": pending_candidate.get("source_ref"),
                    "allow_remote_search": True,
                    "allow_dependency_install": True,
                    "allow_create_fallback": True,
                },
                metadata={**metadata, "acquisition": payload},
            )
            self._save_pending_state(session_id, pending)
            content = f"找到一个需要确认安装的一级能力：{pending_candidate.get('name', '')}。确认后才会下载或安装。"
            self._record_assistant_message(
                session_id,
                content=content,
                status="waiting_input",
                step_count=1,
                agent_name="P2-6B-acquisition",
            )
            return self._chat_return(
                content,
                "waiting_input",
                session_id,
                run_id,
                {
                    "acquisition": payload,
                    "pending_state": "remote_confirmation",
                    "confirmation_required": True,
                    "no_execution_until_confirmed": True,
                    "policy_evidence": metadata.get("policy_evidence") or {},
                },
                requires_input=True,
            )
        if status == SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED:
            plan = payload.get("pending_dependency_plan") or {}
            pending = NaturalLanguagePendingState(
                state_type=NaturalLanguagePendingStateType.DEPENDENCY_CONFIRMATION,
                original_user_input=prompt,
                acquisition_request={
                    "query": prompt,
                    "dependency_confirmation": "none",
                    "confirmed_dependency_plan_id": plan.get("plan_id", ""),
                    "confirmed_skill_id": payload.get("skill_id", ""),
                    "allow_dependency_install": True,
                    "allow_create_fallback": True,
                },
                metadata={**metadata, "acquisition": payload},
            )
            self._save_pending_state(session_id, pending)
            content = f"一级能力需要安装依赖后才能验证：{', '.join(plan.get('dependencies') or [])}。请确认是否继续。"
            self._record_assistant_message(
                session_id,
                content=content,
                status="waiting_input",
                step_count=1,
                agent_name="P2-6B-acquisition",
            )
            return self._chat_return(
                content,
                "waiting_input",
                session_id,
                run_id,
                {
                    "acquisition": payload,
                    "pending_state": "dependency_confirmation",
                    "confirmation_required": True,
                    "no_execution_until_confirmed": True,
                    "policy_evidence": metadata.get("policy_evidence") or {},
                },
                requires_input=True,
            )

        self._clear_pending_state(session_id)
        success = status != SkillAcquisitionStatus.FAILED
        if success:
            execution_ok, execution_content, execution_metadata = (
                await self._execute_acquired_first_level_skill(
                    prompt=prompt,
                    run_id=run_id,
                    acquisition_payload=payload,
                    policy_evidence=metadata.get("policy_evidence") or {},
                )
            )
            self._record_assistant_message(
                session_id,
                content=execution_content,
                status="completed" if execution_ok else "failed",
                step_count=1,
                agent_name="P2-6B-first-level",
            )
            self._mark_session_active(
                session_id, agent_name="P2-6B-first-level", step_count=1
            )
            if not execution_ok and execution_metadata.get("recoverable"):
                return self._execution_recovery_pending_return(
                    session_id=session_id,
                    run_id=run_id,
                    content=execution_content,
                    original_user_input=prompt,
                    failure_evidence=execution_metadata.get("failure_evidence")
                    or execution_metadata.get("provider_failure")
                    or {},
                    confirmed_inputs=execution_metadata.get("inputs") or {},
                    metadata={
                        **metadata,
                        "route_type": "first_level_route",
                        "acquisition": payload,
                        "execution": execution_metadata,
                    },
                    skill_id=execution_metadata.get("skill_id") or payload.get("skill_id", ""),
                )
            return self._chat_return(
                execution_content,
                "success" if execution_ok else "failed",
                session_id,
                run_id,
                {
                    **metadata,
                    "route_type": "first_level_route",
                    "acquisition": payload,
                    "execution": execution_metadata,
                    "policy_evidence": execution_metadata.get("policy_evidence")
                    or metadata.get("policy_evidence")
                    or {},
                    "rendered_execution": execution_metadata.get("rendered_execution", {}),
                    "provider_failure": execution_metadata.get("provider_failure", {}),
                },
            )
        content = (
            f"已获取一级能力：{payload.get('skill_id', '')}，状态：{status.value}。"
            if success
            else f"一级能力获取失败：{payload.get('error_code') or payload.get('failure', '')}"
        )
        self._record_assistant_message(
            session_id,
            content=content,
            status="completed" if success else "failed",
            step_count=1,
            agent_name="P2-6B-acquisition",
        )
        self._mark_session_active(
            session_id, agent_name="P2-6B-acquisition", step_count=1
        )
        return self._chat_return(
            content,
            "success" if success else "failed",
            session_id,
            run_id,
            {
                **metadata,
                "route_type": "first_level_route",
                "acquisition": payload,
                "policy_evidence": metadata.get("policy_evidence") or {},
            },
        )

    @staticmethod
    def _extract_inputs(text: str, required: list[str]) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for key in required:
            pattern = rf"{re.escape(key)}\s*[:=：]\s*([^,，\n]+)"
            match = re.search(pattern, text, flags=re.I)
            if match:
                values[key] = match.group(1).strip()
        if "query" in required and not values.get("query"):
            values["query"] = text.strip()
        return values

    async def _extract_parameters(
        self,
        *,
        pending: dict[str, Any],
        current_reply: str,
        required: list[str],
        dialog_intent: DialogIntentDecision | None = None,
    ) -> ParameterExtractionDecision:
        values: dict[str, Any] = {}
        original = pending.get("original_user_input") or ""
        reply = (current_reply or "").strip()
        ignored_reply = bool(
            dialog_intent
            and dialog_intent.intent
            in {
                DialogIntentType.CONFIRM_CANDIDATE,
                DialogIntentType.CONFIRM_EXECUTION,
                DialogIntentType.SAVE,
                DialogIntentType.END_WITHOUT_SAVE,
                DialogIntentType.ADJUSTMENT_REQUEST,
                DialogIntentType.REJECT_OR_CANCEL,
            }
        )
        extraction_texts = [original]
        if reply and not ignored_reply:
            extraction_texts.append(reply)
        source_text = " ".join(extraction_texts)
        for text in extraction_texts:
            values.update(self._extract_explicit_inputs(text, required))

        if "query" in required and not values.get("query"):
            query_source = original or ("" if ignored_reply else reply)
            values["query"] = query_source.strip()

        for key in required:
            if key in {"query"}:
                continue
            if values.get(key):
                continue
            explicit = self._extract_explicit_inputs(source_text, [key])
            if explicit.get(key):
                values[key] = explicit[key]
                continue
        if self._parameter_extraction_classifier is not None:
            missing_after_rules = [key for key in required if not values.get(key)]
            if missing_after_rules:
                try:
                    raw = self._parameter_extraction_classifier(source_text, required, pending)
                    assisted = await raw if inspect.isawaitable(raw) else raw
                    assisted_values = dict((assisted or {}).get("values") or assisted or {})
                    for key in required:
                        if values.get(key):
                            continue
                        value = assisted_values.get(key) or self._normalized_value_for_key(assisted_values, key)
                        if value:
                            values[key] = value
                except Exception:
                    pass

        values = {key: value for key, value in values.items() if key in required and value}
        policy_decision = await policy_service.normalize_arguments(
            PolicyContext(
                policy_task=PolicyTask.SKILL_INPUTS,
                user_text=reply,
                original_user_input=original,
                pending_state=pending,
                known_inputs=values,
                required_inputs=[],
                skill_context={
                    "candidate": pending.get("candidate") or {},
                    "route_result": pending.get("route_result") or {},
                },
                tool_context={"allowed_fields": required},
                risk_level=PolicyRisk.MEDIUM,
            ),
            fallback_inputs=values,
        )
        policy_values = {
            key: value
            for key, value in policy_decision.normalized_inputs.items()
            if key in required and value
        }
        values.update(policy_values)
        missing = [key for key in required if not values.get(key)]
        return ParameterExtractionDecision(
            values=values,
            missing_inputs=missing,
            confidence=max(policy_decision.confidence, 0.82 if values else 0.2),
            reason=(
                policy_decision.reason
                or "Extracted required inputs from original request and non-dialog reply."
                if values
                else "No required inputs could be extracted."
            ),
            source=NaturalLanguageClassifierSource.LLM
            if policy_decision.source == PolicySource.LLM_AGENT
            else NaturalLanguageClassifierSource.DETERMINISTIC,
            fallback_reason=policy_decision.fallback_reason,
            ignored_reply_as_dialog_intent=ignored_reply,
            policy_evidence=policy_service.evidence(policy_decision),
        )

    @staticmethod
    def _extract_explicit_inputs(text: str, required: list[str]) -> dict[str, Any]:
        values: dict[str, Any] = {}
        for key in required:
            pattern = rf"{re.escape(key)}\s*[:=：]\s*([^,，\n]+)"
            match = re.search(pattern, text or "", flags=re.I)
            if match:
                values[key] = match.group(1).strip()
        return values

    @staticmethod
    def _normalize_natural_inputs(text: str) -> dict[str, Any]:
        return {}

    @staticmethod
    def _normalized_value_for_key(values: dict[str, Any], key: str) -> Any:
        lowered_key = key.lower()
        if lowered_key in {
            "trip_dates",
            "travel_dates",
            "date_range",
            "dates",
            "trip_date",
            "travel_date",
            "date_info",
            "travel_date_info",
            "trip_dates_info",
        }:
            return (
                values.get(key)
                or values.get("date_range")
                or values.get("trip_dates")
                or values.get("travel_dates")
                or values.get("dates")
            )
        if lowered_key in {
            "travelers",
            "travellers",
            "traveler",
            "traveller",
            "people",
            "party",
            "travelers_info",
            "travellers_info",
            "traveler_info",
            "traveller_info",
            "people_info",
            "party_info",
        }:
            return (
                values.get(key)
                or values.get("travelers")
                or values.get("travellers")
                or values.get("traveler")
                or values.get("traveller")
                or values.get("people")
                or values.get("party")
            )
        if lowered_key in {
            "city",
            "destination",
            "location",
            "place",
            "target_city",
            "destination_city",
            "travel_destination",
            "destination_info",
            "location_info",
        }:
            return (
                values.get(key)
                or values.get("city")
                or values.get("destination")
                or values.get("location")
                or values.get("place")
            )
        return values.get(key)

    @staticmethod
    def _extract_natural_input(text: str, key: str) -> str:
        return ""

    @staticmethod
    def _natural_query_from_text(text: str) -> str:
        return (text or "").strip()

    async def _classify_dialog_intent(
        self, text: str, pending: dict[str, Any]
    ) -> DialogIntentDecision:
        deterministic = self._deterministic_dialog_intent(text, pending)
        allowed_actions = self._allowed_dialog_actions(pending)
        fallback_policy = self._dialog_policy_from_intent(
            deterministic,
            allowed_actions=allowed_actions,
            pending=pending,
        )
        context = PolicyContext(
            policy_task=PolicyTask.DIALOG_INTENT,
            user_text=text,
            original_user_input=pending.get("original_user_input") or "",
            pending_state=pending,
            allowed_actions=allowed_actions,
            known_inputs=dict(pending.get("collected_inputs") or {}),
            required_inputs=list(pending.get("missing_inputs") or []),
            risk_level=self._dialog_risk(pending),
        )
        if self._dialog_intent_classifier is not None:
            try:
                raw = self._dialog_intent_classifier(text, pending)
                decision = (
                    raw
                    if isinstance(raw, DialogIntentDecision)
                    else DialogIntentDecision.model_validate(raw)
                )
                if decision.confidence >= 0.45:
                    if decision.intent == DialogIntentType.ADJUSTMENT_REQUEST and decision.safe_to_advance:
                        evidence = dict(decision.policy_evidence or {})
                        evidence.setdefault("allowed_action", "adjustment_request")
                        evidence.setdefault(
                            "next_mutation",
                            "auto_compose_adjusted_second_level_skill",
                        )
                        decision = decision.model_copy(update={"policy_evidence": evidence})
                    policy_evidence = policy_service.evidence(
                        self._dialog_policy_from_intent(
                            decision,
                            allowed_actions=allowed_actions,
                            pending=pending,
                        )
                    )
                    policy_evidence.update(decision.policy_evidence or {})
                    return decision.model_copy(update={"policy_evidence": policy_evidence})
            except Exception as exc:
                deterministic = deterministic.model_copy(
                    update={
                        "source": NaturalLanguageClassifierSource.FALLBACK,
                        "fallback_reason": f"dialog_intent_classifier_failed:{exc}",
                    }
                )
                fallback_policy = self._dialog_policy_from_intent(
                    deterministic,
                    allowed_actions=allowed_actions,
                    pending=pending,
                )
        policy_decision = await policy_service.decide_dialog(
            context,
            fallback_decision=fallback_policy,
        )
        if fallback_policy.fallback_reason and not policy_decision.fallback_reason:
            policy_decision = policy_decision.model_copy(
                update={"fallback_reason": fallback_policy.fallback_reason}
            )
        mapped_intent = self._intent_from_policy_decision(policy_decision.decision)
        action_intent = self._intent_from_policy_decision(policy_decision.allowed_action)
        if (
            mapped_intent == DialogIntentType.ASK_QUESTION_OR_AMBIGUOUS
            and policy_decision.allowed_action in allowed_actions
            and action_intent != DialogIntentType.ASK_QUESTION_OR_AMBIGUOUS
        ):
            mapped_intent = action_intent
        source = (
            NaturalLanguageClassifierSource.LLM
            if policy_decision.source == PolicySource.LLM_AGENT
            else NaturalLanguageClassifierSource.FALLBACK
            if policy_decision.source in {PolicySource.FALLBACK, PolicySource.TEST_FAKE}
            else NaturalLanguageClassifierSource.DETERMINISTIC
        )
        safe = bool(
            policy_decision.allowed_action
            and policy_decision.allowed_action in allowed_actions
            and not policy_decision.safety_blocks
            and policy_decision.confidence >= 0.45
        )
        return DialogIntentDecision(
            intent=mapped_intent,
            confidence=policy_decision.confidence,
            reason=policy_decision.reason,
            source=source,
            fallback_reason=policy_decision.fallback_reason,
            safe_to_advance=safe,
            policy_evidence=policy_service.evidence(policy_decision),
        )

    @staticmethod
    def _intent_from_policy_decision(decision: str) -> DialogIntentType:
        normalized = (decision or "").strip().lower()
        mapping = {
            "confirm": DialogIntentType.CONFIRM_EXECUTION,
            "confirm_candidate": DialogIntentType.CONFIRM_CANDIDATE,
            "confirm_execution": DialogIntentType.CONFIRM_EXECUTION,
            "parameter_confirmation": DialogIntentType.CONFIRM_EXECUTION,
            "remote_confirmation": DialogIntentType.CONFIRM_EXECUTION,
            "dependency_confirmation": DialogIntentType.CONFIRM_EXECUTION,
            "reject": DialogIntentType.REJECT_OR_CANCEL,
            "reject_or_cancel": DialogIntentType.REJECT_OR_CANCEL,
            "cancel": DialogIntentType.REJECT_OR_CANCEL,
            "modify": DialogIntentType.PROVIDE_MISSING_INPUT,
            "input_completion": DialogIntentType.PROVIDE_MISSING_INPUT,
            "provide_missing_input": DialogIntentType.PROVIDE_MISSING_INPUT,
            "save": DialogIntentType.SAVE,
            "end_without_save": DialogIntentType.END_WITHOUT_SAVE,
            "adjust": DialogIntentType.ADJUSTMENT_REQUEST,
            "adjustment_request": DialogIntentType.ADJUSTMENT_REQUEST,
            "trigger_create": DialogIntentType.CONFIRM_EXECUTION,
            "trigger_control": DialogIntentType.CONFIRM_EXECUTION,
            "clarification_continue": DialogIntentType.PROVIDE_MISSING_INPUT,
        }
        return mapping.get(normalized, DialogIntentType.ASK_QUESTION_OR_AMBIGUOUS)

    def _dialog_policy_from_intent(
        self,
        intent: DialogIntentDecision,
        *,
        allowed_actions: list[str],
        pending: dict[str, Any],
    ) -> DialogPolicyDecision:
        allowed_action = self._allowed_action_for_intent(intent.intent, pending)
        if allowed_action not in allowed_actions:
            allowed_action = ""
        return DialogPolicyDecision(
            decision=intent.intent.value,
            confidence=intent.confidence,
            allowed_action=allowed_action if intent.safe_to_advance else "",
            reason=intent.reason,
            missing_inputs=list(pending.get("missing_inputs") or []),
            next_mutation=self._next_mutation_for_action(allowed_action),
            risk=self._dialog_risk(pending),
            source=PolicySource.DETERMINISTIC_GUARDRAIL
            if intent.source == NaturalLanguageClassifierSource.DETERMINISTIC
            else PolicySource.FALLBACK,
            fallback_reason=intent.fallback_reason,
        )

    @staticmethod
    def _allowed_dialog_actions(pending: dict[str, Any]) -> list[str]:
        state_type = pending.get("state_type") or ""
        mapping = {
            NaturalLanguagePendingStateType.CANDIDATE_CONFIRMATION.value: [
                "confirm_candidate",
                "reject_or_cancel",
                "adjustment_request",
            ],
            NaturalLanguagePendingStateType.INPUT_COMPLETION.value: [
                "provide_missing_input",
                "reject_or_cancel",
            ],
            NaturalLanguagePendingStateType.PARAMETER_CONFIRMATION.value: [
                "confirm_execution",
                "provide_missing_input",
                "reject_or_cancel",
            ],
            NaturalLanguagePendingStateType.REMOTE_CONFIRMATION.value: [
                "confirm_execution",
                "reject_or_cancel",
            ],
            NaturalLanguagePendingStateType.DEPENDENCY_CONFIRMATION.value: [
                "confirm_execution",
                "reject_or_cancel",
            ],
            NaturalLanguagePendingStateType.AUTO_COMPOSE_REMOTE_CONFIRMATION.value: [
                "confirm_execution",
                "reject_or_cancel",
            ],
            NaturalLanguagePendingStateType.AUTO_COMPOSE_DEPENDENCY_CONFIRMATION.value: [
                "confirm_execution",
                "reject_or_cancel",
            ],
            NaturalLanguagePendingStateType.AUTO_COMPOSE_CAPABILITY_CHOICE.value: [
                "provide_missing_input",
                "reject_or_cancel",
            ],
            NaturalLanguagePendingStateType.EXECUTION_RECOVERY_CHOICE.value: [
                "provide_missing_input",
                "confirm_execution",
                "reject_or_cancel",
            ],
            NaturalLanguagePendingStateType.POST_EXECUTION_REVIEW.value: [
                "save",
                "end_without_save",
                "adjustment_request",
            ],
            NaturalLanguagePendingStateType.TRIGGER_CONFIRMATION.value: [
                "confirm_execution",
                "reject_or_cancel",
            ],
            NaturalLanguagePendingStateType.TRIGGER_CLARIFICATION.value: [
                "provide_missing_input",
                "reject_or_cancel",
            ],
            NaturalLanguagePendingStateType.CLARIFICATION.value: [
                "provide_missing_input",
                "reject_or_cancel",
            ],
        }
        return mapping.get(state_type, [])

    @staticmethod
    def _allowed_action_for_intent(
        intent: DialogIntentType, pending: dict[str, Any]
    ) -> str:
        state_type = pending.get("state_type") or ""
        if intent == DialogIntentType.REJECT_OR_CANCEL:
            return "reject_or_cancel"
        if intent == DialogIntentType.CONFIRM_CANDIDATE:
            return "confirm_candidate"
        if intent == DialogIntentType.CONFIRM_EXECUTION:
            return "confirm_execution"
        if intent == DialogIntentType.PROVIDE_MISSING_INPUT:
            return "provide_missing_input"
        if intent == DialogIntentType.SAVE:
            return "save"
        if intent == DialogIntentType.END_WITHOUT_SAVE:
            return "end_without_save"
        if intent == DialogIntentType.ADJUSTMENT_REQUEST:
            return "adjustment_request"
        return "provide_missing_input" if state_type == NaturalLanguagePendingStateType.CLARIFICATION.value else ""

    @staticmethod
    def _next_mutation_for_action(action: str) -> str:
        return {
            "confirm_candidate": "collect_or_confirm_parameters",
            "confirm_execution": "execute_or_continue_confirmed_operation",
            "reject_or_cancel": "cancel_pending_operation",
            "save": "save_second_level_skill_asset",
            "end_without_save": "clear_pending_review",
            "adjustment_request": "auto_compose_adjusted_second_level_skill",
            "provide_missing_input": "update_pending_inputs",
        }.get(action, "")

    @staticmethod
    def _dialog_risk(pending: dict[str, Any]) -> PolicyRisk:
        state_type = pending.get("state_type") or ""
        if state_type in {
            NaturalLanguagePendingStateType.REMOTE_CONFIRMATION.value,
            NaturalLanguagePendingStateType.DEPENDENCY_CONFIRMATION.value,
            NaturalLanguagePendingStateType.AUTO_COMPOSE_REMOTE_CONFIRMATION.value,
            NaturalLanguagePendingStateType.AUTO_COMPOSE_DEPENDENCY_CONFIRMATION.value,
            NaturalLanguagePendingStateType.PARAMETER_CONFIRMATION.value,
            NaturalLanguagePendingStateType.TRIGGER_CONFIRMATION.value,
        }:
            return PolicyRisk.HIGH
        if state_type in {
            NaturalLanguagePendingStateType.POST_EXECUTION_REVIEW.value,
            NaturalLanguagePendingStateType.CANDIDATE_CONFIRMATION.value,
        }:
            return PolicyRisk.MEDIUM
        return PolicyRisk.LOW

    def _deterministic_dialog_intent(
        self, text: str, pending: dict[str, Any]
    ) -> DialogIntentDecision:
        return DialogIntentDecision(
            intent=DialogIntentType.ASK_QUESTION_OR_AMBIGUOUS,
            confidence=0.0,
            reason="LLM-agent dialog policy is required for pending continuation.",
            source=NaturalLanguageClassifierSource.DETERMINISTIC,
            safe_to_advance=False,
        )

    def _render_execution_result(
        self,
        *,
        original_user_request: str,
        candidate: dict[str, Any],
        inputs: dict[str, Any],
        execution_payload: dict[str, Any],
        execution_summary: dict[str, Any],
    ) -> RenderedExecutionResult:
        records, provider, artifacts = self._extract_data_records(
            execution_payload, execution_summary
        )
        limitations: list[str] = []
        if execution_payload.get("status") == "failed":
            answer = "二级能力执行失败：" + (
                execution_summary.get("message")
                or execution_summary.get("summary")
                or execution_payload.get("message")
                or "未返回可用结果"
            )
            limitations.append(execution_summary.get("error_code") or "execution_failed")
            return RenderedExecutionResult(
                user_facing_answer=answer,
                data_source_summary=provider or "unknown",
                limitations=[item for item in limitations if item],
                artifact_refs=artifacts,
            )

        data_errors = self._extract_data_errors(execution_summary)
        if data_errors:
            limitations.extend(data_errors[:3])
        provider_blocker = self._provider_evidence_blocker(
            candidate=candidate,
            inputs=inputs,
            records=records,
            provider=provider,
            data_errors=data_errors,
            execution_summary=execution_summary,
            original_user_request=original_user_request,
        )
        if provider_blocker:
            limitations.append(provider_blocker["error_code"])
            return RenderedExecutionResult(
                user_facing_answer=provider_blocker["message"],
                data_source_summary=provider_blocker.get("provider") or provider or "unknown",
                limitations=[item for item in limitations if item],
                artifact_refs=artifacts,
            )

        complex_preview = self._complex_result_preview(execution_summary, records)
        if complex_preview and self._has_multiple_first_level_results(execution_summary):
            weather = ""
            if records and self._looks_like_weather(candidate, inputs, records):
                first = self._select_weather_record(records, inputs)
                extra = first.get("extra") or {}
                location = first.get("location") or self._weather_location_from_query(
                    inputs.get("query") or original_user_request
                )
                weather = f"{location} {extra.get('date') or '目标日期'} 天气"
                if extra.get("temperature_min") is not None or extra.get("temperature_max") is not None:
                    weather += f"：{extra.get('temperature_min')}~{extra.get('temperature_max')}°C。"
            source_text = f"数据源：{provider or 'unknown'}"
            answer = (weather + "\n" if weather else "") + complex_preview + f"\n{source_text}。"
            return RenderedExecutionResult(
                user_facing_answer=answer,
                data_source_summary=source_text,
                limitations=limitations,
                artifact_refs=artifacts,
            )

        if records and self._looks_like_weather(candidate, inputs, records):
            selected_records = self._select_weather_records(records, inputs)
            first = selected_records[0] if selected_records else self._select_weather_record(records, inputs)
            extra = first.get("extra") or {}
            provider = provider or extra.get("provider") or "unknown"
            rendered_days: list[str] = []
            for record in selected_records or [first]:
                rec_extra = record.get("extra") or {}
                location = record.get("location") or self._weather_location_from_query(
                    inputs.get("query") or original_user_request
                )
                date = rec_extra.get("date") or "目标日期"
                day_parts = [f"{location} {date} 天气"]
                temp_min = rec_extra.get("temperature_min")
                temp_max = rec_extra.get("temperature_max")
                rain = rec_extra.get("precipitation_probability_max")
                wind = rec_extra.get("wind_speed_10m_max")
                if temp_min is not None or temp_max is not None:
                    day_parts.append(f"气温 {temp_min}~{temp_max}°C")
                if rain is not None:
                    day_parts.append(f"降雨概率 {rain}%")
                if wind is not None:
                    day_parts.append(f"最大风速 {wind} km/h")
                rendered_days.append("；".join(day_parts))
            source_text = (
                "这是 mock 数据，不是真实天气"
                if "mock" in str(provider).lower()
                else f"数据源：{provider}"
            )
            if "mock" in str(provider).lower():
                limitations.append("mock data")
            answer = "\n".join(rendered_days) + f"。{source_text}。"
            return RenderedExecutionResult(
                user_facing_answer=answer,
                data_source_summary=source_text,
                limitations=limitations,
                artifact_refs=artifacts,
            )

        summary = execution_summary.get("summary") or execution_payload.get("summary") or ""
        if data_errors:
            provider = provider or self._provider_from_refs(
                ((candidate.get("capability_summary") or {}).get("first_level_refs") or [])
            )
            answer = (
                "执行已完成，但真实 provider 没有返回可用记录。"
                + "；".join(data_errors[:3])
            )
            return RenderedExecutionResult(
                user_facing_answer=answer,
                data_source_summary=provider or "unknown",
                limitations=limitations,
                artifact_refs=artifacts,
            )
        if records:
            preview = "；".join(
                str(record.get("title") or record.get("id") or record)[:80]
                for record in records[:3]
            )
            answer = f"已完成执行，返回 {len(records)} 条结果。{preview}"
        else:
            answer = "已完成执行。" + (str(summary) if summary else "结果已记录在执行证据中。")
        return RenderedExecutionResult(
            user_facing_answer=answer,
            data_source_summary=provider or "unknown",
            limitations=limitations,
            artifact_refs=artifacts,
        )

    def _provider_evidence_blocker(
        self,
        *,
        candidate: dict[str, Any],
        inputs: dict[str, Any],
        records: list[dict[str, Any]],
        provider: str,
        data_errors: list[str],
        execution_summary: dict[str, Any],
        original_user_request: str,
    ) -> dict[str, str]:
        provider_from_refs = self._provider_from_refs(
            ((candidate.get("capability_summary") or {}).get("first_level_refs") or [])
        )
        provider_text = str(provider or provider_from_refs or "").lower()
        serialized = json.dumps(execution_summary, ensure_ascii=False).lower()
        if (
            "mock" in provider_text
            or "demo" in provider_text
            or "mock-weather" in serialized
            or "示例数据" in serialized
        ):
            return {
                "error_code": "mock_provider_rejected",
                "message": "真实 provider 校验失败：返回的是 mock/demo 数据，未作为成功结果。",
                "provider": provider or "mock",
            }
        provider_backed = bool(provider_text) or self._looks_like_weather(candidate, inputs, records)
        if provider_backed and data_errors:
            return {
                "error_code": "provider_error",
                "message": "真实 provider 返回错误，未作为成功结果：" + "；".join(data_errors[:3]),
                "provider": provider or provider_from_refs or "unknown",
            }
        if (
            provider_backed
            and execution_summary.get("first_level_results")
            and not records
        ):
            return {
                "error_code": "provider_empty_result",
                "message": "真实 provider 没有返回可用记录，未作为成功结果。",
                "provider": provider or provider_from_refs or "unknown",
            }
        requested_dates = self._requested_dates_from_inputs(inputs)
        if provider_backed and requested_dates:
            returned_dates = {
                str((record.get("extra") or {}).get("date") or record.get("date") or "").strip()
                for record in records
                if isinstance(record, dict)
            }
            returned_dates.discard("")
            missing_dates = [item for item in requested_dates if item not in returned_dates]
            if missing_dates:
                return {
                    "error_code": "provider_date_coverage_mismatch",
                    "message": (
                        "真实 provider 返回日期未覆盖请求日期，未作为完整成功结果："
                        + "，".join(missing_dates)
                    ),
                    "provider": provider or provider_from_refs or "unknown",
                }
        return {}

    @staticmethod
    def _requested_dates_from_inputs(inputs: dict[str, Any]) -> list[str]:
        raw_values: list[Any] = [
            inputs.get("target_date"),
            inputs.get("date"),
        ]
        adapter_config = inputs.get("adapter_config") if isinstance(inputs.get("adapter_config"), dict) else {}
        raw_values.extend([adapter_config.get("target_date"), adapter_config.get("date")])
        for container in (inputs, adapter_config):
            date_range = container.get("date_range") if isinstance(container, dict) else None
            if isinstance(date_range, dict):
                start = str(date_range.get("start") or date_range.get("from") or "").strip()
                end = str(date_range.get("end") or date_range.get("to") or "").strip()
                if start and end:
                    try:
                        start_date = dt.date.fromisoformat(start)
                        end_date = dt.date.fromisoformat(end)
                    except ValueError:
                        start_date = end_date = None
                    if start_date and end_date and start_date <= end_date:
                        return [
                            (start_date + dt.timedelta(days=offset)).isoformat()
                            for offset in range((end_date - start_date).days + 1)
                        ]
                raw_values.extend([start, end])
            elif isinstance(date_range, list):
                raw_values.extend(date_range)
            elif date_range not in (None, ""):
                raw_values.append(date_range)
        dates: list[str] = []
        for value in raw_values:
            if value in (None, ""):
                continue
            for match in re.findall(r"20\d{2}-\d{2}-\d{2}", str(value)):
                if match not in dates:
                    dates.append(match)
        return dates

    @staticmethod
    def _has_multiple_first_level_results(execution_summary: dict[str, Any]) -> bool:
        return len(execution_summary.get("first_level_results") or []) >= 2

    def _complex_result_preview(
        self, execution_summary: dict[str, Any], records: list[dict[str, Any]]
    ) -> str:
        chunks: list[str] = []
        for result in execution_summary.get("first_level_results") or []:
            for step in result.get("steps") or []:
                data = self._json_dict(step.get("output"))
                if not data:
                    continue
                for key in ["answer", "summary", "content", "result", "message"]:
                    value = data.get(key)
                    if isinstance(value, str) and value.strip():
                        chunks.append(value.strip())
                extra = data.get("extra") if isinstance(data.get("extra"), dict) else {}
                for key in ["answer", "summary", "cli_output", "stdout"]:
                    value = extra.get(key)
                    if isinstance(value, str) and value.strip():
                        chunks.append(value.strip())
                for record in data.get("records") or []:
                    rec_extra = record.get("extra") if isinstance(record.get("extra"), dict) else {}
                    for key in ["answer", "summary", "cli_output", "description"]:
                        value = rec_extra.get(key) or record.get(key)
                        if isinstance(value, str) and value.strip():
                            chunks.append(value.strip())
                    title = record.get("title")
                    if title and not self._record_looks_weather(record):
                        chunks.append(str(title))
        for record in records:
            if self._record_looks_weather(record):
                continue
            title = record.get("title") or record.get("summary") or record.get("description")
            if title:
                chunks.append(str(title))
        cleaned = []
        for chunk in chunks:
            text = re.sub(r"</?answer>", "", chunk, flags=re.I).strip()
            text = re.sub(r"\n{3,}", "\n\n", text)
            if text and text not in cleaned:
                cleaned.append(text)
        if not cleaned:
            return ""
        preview = "\n".join(cleaned)
        return preview[:2200].rstrip()

    @staticmethod
    def _record_looks_weather(record: dict[str, Any]) -> bool:
        return any(
            term in json.dumps(record, ensure_ascii=False).lower()
            for term in ["temperature", "precipitation", "wind_speed", "weather", "天气"]
        )

    def _extract_data_records(
        self, execution_payload: dict[str, Any], execution_summary: dict[str, Any]
    ) -> tuple[list[dict[str, Any]], str, list[str]]:
        artifacts: list[str] = []
        for key in ["skill_execution_report_path", "skill_execution_report_paths"]:
            value = execution_payload.get(key)
            if isinstance(value, list):
                artifacts.extend(str(item) for item in value if item)
            elif value:
                artifacts.append(str(value))
        records: list[dict[str, Any]] = []
        provider = ""
        for result in execution_summary.get("first_level_results") or []:
            for step in result.get("steps") or []:
                output = step.get("output")
                data = self._json_dict(output)
                if not data:
                    continue
                records.extend(data.get("records") or [])
                for record in data.get("records") or []:
                    extra = record.get("extra") or {}
                    provider = provider or str(extra.get("provider") or "")
                provider = provider or str(data.get("provider") or "")
        return records, provider, list(dict.fromkeys(artifacts))

    def _extract_data_errors(self, execution_summary: dict[str, Any]) -> list[str]:
        errors: list[str] = []
        for result in execution_summary.get("first_level_results") or []:
            for step in result.get("steps") or []:
                data = self._json_dict(step.get("output"))
                for error in data.get("errors") or []:
                    errors.append(str(error))
        return errors

    @staticmethod
    def _json_dict(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return value
        try:
            parsed = json.loads(str(value))
        except Exception:
            return {}
        return parsed if isinstance(parsed, dict) else {}

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return (str(exc) or exc.__class__.__name__).splitlines()[0][:300]

    @staticmethod
    def _int_or_none(value: Any) -> int | None:
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _looks_like_weather(
        candidate: dict[str, Any], inputs: dict[str, Any], records: list[dict[str, Any]]
    ) -> bool:
        temperature_fields = {
            "temperature_max",
            "temperature_min",
            "temperature_2m_max",
            "temperature_2m_min",
            "precipitation_probability_max",
            "wind_speed_10m_max",
        }
        for record in records:
            extra = record.get("extra") if isinstance(record.get("extra"), dict) else {}
            if temperature_fields & set(extra.keys()):
                return True
        return False

    @staticmethod
    def _weather_location_from_query(query: str) -> str:
        return str(query or "目标地点")

    @staticmethod
    def _select_weather_record(records: list[dict[str, Any]], inputs: dict[str, Any]) -> dict[str, Any]:
        if not records:
            return {}
        adapter_config = inputs.get("adapter_config") if isinstance(inputs.get("adapter_config"), dict) else {}
        target_date = str(
            inputs.get("target_date")
            or inputs.get("date")
            or adapter_config.get("target_date")
            or adapter_config.get("date")
            or ""
        ).strip()
        if target_date:
            for record in records:
                extra = record.get("extra") if isinstance(record.get("extra"), dict) else {}
                if str(extra.get("date") or record.get("date") or "").strip() == target_date:
                    return record
        index = ChatAgentRuntime._int_or_none(
            inputs.get("forecast_day_index")
            or adapter_config.get("forecast_day_index")
        )
        if index is not None and 0 <= index < len(records):
            return records[index]
        return records[0]

    @staticmethod
    def _select_weather_records(records: list[dict[str, Any]], inputs: dict[str, Any]) -> list[dict[str, Any]]:
        requested = ChatAgentRuntime._requested_dates_from_inputs(inputs)
        if not requested:
            return []
        by_date: dict[str, dict[str, Any]] = {}
        for record in records:
            extra = record.get("extra") if isinstance(record.get("extra"), dict) else {}
            date = str(extra.get("date") or record.get("date") or "").strip()
            if date:
                by_date[date] = record
        return [by_date[item] for item in requested if item in by_date]

    @staticmethod
    def _candidate_display_name(candidate: dict[str, Any]) -> str:
        summary = candidate.get("capability_summary") or {}
        definition = candidate.get("definition") or {}
        return (
            summary.get("name")
            or definition.get("name")
            or candidate.get("candidate_id")
            or candidate.get("second_level_skill_id")
            or "可复用二级能力"
        )

    @staticmethod
    def _candidate_description(candidate: dict[str, Any]) -> str:
        summary = candidate.get("capability_summary") or {}
        definition = candidate.get("definition") or {}
        return (
            summary.get("description")
            or candidate.get("why_suitable")
            or definition.get("description")
            or definition.get("user_goal")
            or ""
        )

    @staticmethod
    def _candidate_tags(candidate: dict[str, Any]) -> list[str]:
        tags: list[str] = []
        source = candidate.get("source")
        if source:
            tags.append(str(source))
        definition = candidate.get("definition") or {}
        intent = definition.get("intent")
        if intent:
            tags.append(str(intent))
        return tags[:8]

    @staticmethod
    def _candidate_assembly_run_id(candidate: dict[str, Any]) -> str | None:
        auto = candidate.get("auto_composition") or {}
        validation = auto.get("validation") or {}
        return validation.get("run_id")

    @staticmethod
    def _adjustment_validation_inputs(
        original: str, adjustment: str, inputs: dict[str, Any]
    ) -> dict[str, Any]:
        text = f"{original} {adjustment}".strip()
        values = dict(inputs)
        values.setdefault("query", text or original or adjustment)
        return values

    @staticmethod
    def _max_first_level_skills_for_need(text: str) -> int:
        return 3

    @staticmethod
    def _should_recompose_candidate(intent: DialogIntentDecision) -> bool:
        return bool(intent.intent == DialogIntentType.ADJUSTMENT_REQUEST and intent.safe_to_advance)

    @staticmethod
    def _candidate_prompt(route_result: NaturalLanguageRouteResult) -> str:
        lines = ["我找到了可复用的候选能力，请确认是否使用："]
        for index, candidate in enumerate(route_result.candidates, start=1):
            payload = candidate.model_dump(mode="json")
            presentation = ChatAgentRuntime._candidate_presentation(payload)
            lines.append(
                f"{index}. {presentation.name} - {presentation.match_reason}"
                + ChatAgentRuntime._format_candidate_presentation(presentation)
            )
        lines.append("你可以回复“用第一个”“确认”或“取消”。")
        return "\n".join(lines)

    @staticmethod
    def _candidate_presentation(candidate: dict[str, Any]) -> CandidatePresentationSummary:
        summary = candidate.get("capability_summary") or {}
        io_summary = candidate.get("input_output_summary") or {}
        definition = candidate.get("definition") or {}
        name = (
            summary.get("name")
            or definition.get("name")
            or candidate.get("candidate_id")
            or candidate.get("second_level_skill_id")
            or "可复用二级能力"
        )
        provider = (
            candidate.get("provider")
            or summary.get("provider")
            or ChatAgentRuntime._provider_from_refs(summary.get("first_level_refs") or [])
            or "unknown"
        )
        source = str(candidate.get("source") or "unknown")
        candidate_for_risk = dict(candidate)
        candidate_for_risk.pop("presentation", None)
        is_mock = any(
            term in json.dumps(candidate_for_risk, ensure_ascii=False).lower()
            for term in ["mock", "demo", "示例"]
        )
        coverage = (
            candidate.get("capability_coverage")
            or summary.get("capability_coverage")
            or {}
        )
        risks: list[str] = []
        if is_mock:
            provider = "mock"
            risks.append("mock/demo 数据，不能当作真实 provider 成功")
        if provider in {"unknown", ""}:
            risks.append("数据源未知，执行前需保留验证结果")
        if source == "auto_composed":
            risks.append("自动生成候选，执行前需要确认输入和预期输出")
        missing_areas = list(coverage.get("missing_capability_areas") or [])
        required_areas = list(coverage.get("required_capability_areas") or [])
        covered_areas = list(coverage.get("covered_capability_areas") or [])
        coverage_sufficient = bool(coverage.get("coverage_sufficient", True))
        if required_areas and not coverage_sufficient:
            risks.append("覆盖不足，缺少：" + "、".join(missing_areas))
        constraint_match = dict(coverage.get("constraint_match") or candidate.get("constraint_match") or {})
        if constraint_match.get("is_match") is False:
            risks.append(
                "约束不匹配："
                + str(
                    constraint_match.get("reason")
                    or "、".join(constraint_match.get("mismatched_constraints") or [])
                    or "候选与当前需求不一致"
                )
            )
        expected = (
            str(io_summary.get("output_summary") or "")
            or str(io_summary.get("output_schema") or "")
            or "返回结构化执行结果并渲染为用户可读摘要"
        )
        return CandidatePresentationSummary(
            name=str(name),
            match_reason=str(candidate.get("why_suitable") or "; ".join(candidate.get("match_reasons") or [])),
            source=source,
            provider=str(provider or "unknown"),
            required_inputs=list(candidate.get("required_inputs") or []),
            expected_output=expected,
            risks=risks,
            is_mock_or_demo=is_mock,
            required_capability_areas=required_areas,
            covered_capability_areas=covered_areas,
            missing_capability_areas=missing_areas,
            coverage_sufficient=coverage_sufficient,
            constraint_match=constraint_match,
        )

    @staticmethod
    def _provider_from_refs(refs: list[dict[str, Any]]) -> str:
        for ref in refs:
            for key in ("provider", "source_type", "platform", "category"):
                value = str(ref.get(key) or "").strip()
                if value:
                    return value
        return ""

    @staticmethod
    def _format_candidate_presentation(presentation: CandidatePresentationSummary) -> str:
        risks = "；".join(presentation.risks) if presentation.risks else "无明显高风险"
        inputs = ", ".join(presentation.required_inputs) if presentation.required_inputs else "无"
        coverage = ""
        if presentation.required_capability_areas:
            coverage = (
                f"；覆盖：{', '.join(presentation.covered_capability_areas) or '无'}"
                f"；缺少：{', '.join(presentation.missing_capability_areas) or '无'}"
            )
        return (
            f"\n   来源：{presentation.source}；数据源：{presentation.provider}；"
            f"需要输入：{inputs}；预期输出：{presentation.expected_output}{coverage}；风险/限制：{risks}"
        )

    @staticmethod
    def _route_metadata(route_result: NaturalLanguageRouteResult) -> dict[str, Any]:
        classification = (
            route_result.classification.model_dump(mode="json")
            if route_result.classification
            else {}
        )
        policy_evidence = ChatAgentRuntime._route_policy_evidence(route_result)
        route_correction_reason = ""
        first_level_sufficient = False
        fallback_reason = classification.get("fallback_reason", "")
        if str(fallback_reason).startswith("first_level_capability_sufficiency_correction"):
            route_correction_reason = fallback_reason
            first_level_sufficient = True
        return {
            "steps": 1,
            "agent": "P2-6B-router",
            "timestamp": _utc_now(),
            "route_type": route_result.route_type.value,
            "next_action": route_result.next_action.value,
            "classifier_source": classification.get("classifier_source"),
            "fallback_reason": fallback_reason,
            "route_correction_reason": route_correction_reason,
            "first_level_sufficient": first_level_sufficient,
            "classification": classification,
            "policy_evidence": policy_evidence,
        }

    @staticmethod
    def _route_policy_evidence(route_result: Any) -> dict[str, Any]:
        classification = (
            route_result.classification.model_dump(mode="json")
            if getattr(route_result, "classification", None)
            else {}
        )
        source = classification.get("classifier_source") or getattr(route_result, "classifier_source", "")
        fallback_reason = classification.get("fallback_reason") or getattr(
            route_result, "fallback_reason", ""
        )
        confidence = classification.get("confidence") or getattr(route_result, "confidence", 0.0)
        return {
            "policy_source": source or "fallback",
            "confidence": confidence or 0.0,
            "normalized_inputs": {
                "route_type": getattr(getattr(route_result, "route_type", ""), "value", "")
                or str(getattr(route_result, "route_type", "") or ""),
                "first_level_query": getattr(route_result, "first_level_query", "") or "",
            },
            "fallback_reason": fallback_reason or "",
            "safety_blocks": [],
            "next_action": getattr(getattr(route_result, "next_action", ""), "value", "")
            or str(getattr(route_result, "next_action", "") or ""),
        }

    def _chat_only_policy_evidence(self, session_id: str) -> dict[str, Any]:
        metadata = self._store.get_chat_session_metadata(session_id)
        evidence = metadata.get("chat_policy_evidence")
        if isinstance(evidence, dict) and evidence:
            return evidence
        return {
            "policy_source": "deterministic_guardrail",
            "confidence": 0.0,
            "normalized_inputs": {"route_type": "chat_only"},
            "fallback_reason": "chat_only_agent_path",
            "safety_blocks": [],
            "next_action": "chat",
        }

    @staticmethod
    def _dump_model(value: Any) -> dict[str, Any]:
        if hasattr(value, "model_dump"):
            return value.model_dump(mode="json")
        return value if isinstance(value, dict) else {}

    @staticmethod
    def _chat_return(
        content: str,
        status: str,
        session_id: str,
        run_id: str,
        metadata: dict[str, Any],
        *,
        requires_input: bool = False,
    ) -> dict[str, Any]:
        return {
            "content": content,
            "status": status,
            "session_id": session_id,
            "run_id": run_id,
            "requires_input": requires_input,
            "metadata": {**metadata, "timestamp": metadata.get("timestamp") or _utc_now()},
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
            resolved_session_id = self._ensure_session(session_id)
            start = {
                "type": "start",
                "content": f"Start processing: {prompt[:80]}",
                "session_id": resolved_session_id,
                "timestamp": _utc_now(),
            }
            yield f"data: {json.dumps(start, ensure_ascii=False)}\n\n"
            try:
                p2_6b_result = await self._handle_p2_6b_interaction(
                    prompt,
                    resolved_session_id,
                    run_id=session_id,
                )
            except Exception as exc:
                self.last_error = str(exc)
                error_event = {
                    "type": "error",
                    "content": f"Processing failed: {str(exc)}",
                    "step": 1,
                    "session_id": resolved_session_id,
                    "timestamp": _utc_now(),
                }
                yield f"data: {json.dumps(error_event, ensure_ascii=False)}\n\n"
                return
            if p2_6b_result is not None:
                yield self._chat_result_to_sse(p2_6b_result)
                return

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
    def _chat_result_to_sse(result: dict[str, Any]) -> str:
        status = result.get("status")
        event_type = "complete"
        if result.get("requires_input") or status == "waiting_input":
            event_type = "requires_input"
        elif status in {"failed", "error"}:
            event_type = "error"
        event = {
            "type": event_type,
            "content": result.get("content", ""),
            "step": result.get("metadata", {}).get("steps", 1),
            "session_id": result.get("session_id"),
            "run_id": result.get("run_id"),
            "metadata": result.get("metadata", {}),
            "timestamp": _utc_now(),
        }
        return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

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
