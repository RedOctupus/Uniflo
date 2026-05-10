"""Agent hook for task workspace bookkeeping."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from typing import Any

from loguru import logger

from uniflo.agent.hook import AgentHook, AgentHookContext
from uniflo.runs.service import RunStore
from uniflo.trace.store import TraceStore
from uniflo.workspaces.service import (
    TaskWorkspaceService,
    _looks_like_lightweight_info_query,
    _workspace_title_transcript_for_llm,
    build_user_turns_match_query_from_messages,
)


def _parse_json_object(value: Any) -> dict[str, Any] | None:
    if isinstance(value, dict):
        return value
    if not isinstance(value, str):
        return None
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


class TaskWorkspaceHook(AgentHook):
    """Attach tool-using runs to task workspaces and capture plans/results."""

    def __init__(
        self,
        *,
        workspace_service: TaskWorkspaceService,
        run_store: RunStore,
        trace_store: TraceStore,
        run_id_getter: Callable[[], str | None],
        workspace_id: str | None = None,
        session_key: str | None = None,
        on_workspace_linked: Callable[[str], Awaitable[None]] | None = None,
        agent_loop: Any | None = None,
        force_task_workspace: bool = False,
    ) -> None:
        super().__init__(reraise=False)
        self.workspace_service = workspace_service
        self.run_store = run_store
        self.trace_store = trace_store
        self._run_id_getter = run_id_getter
        self.workspace_id = workspace_id
        self.session_key = session_key
        self._on_workspace_linked = on_workspace_linked
        self._agent_loop = agent_loop
        self.force_task_workspace = force_task_workspace
        self._attached = False
        self._result_recorded = False
        self._context_snapshot_recorded = False

    async def before_execute_tools(self, context: AgentHookContext) -> None:
        try:
            run_id = self._run_id_getter()
            if run_id is None:
                return
            workspace_id = self.workspace_id
            if workspace_id is None and self._has_workspace_trigger(context):
                if self.force_task_workspace and not _looks_like_lightweight_info_query(
                    self._latest_user_input(context.messages)
                ):
                    workspace_id = await self._create_draft_workspace_async(context)
                    self.workspace_id = workspace_id
                    self.trace_store.append(
                        run_id,
                        "workspace_created",
                        {"workspace_id": workspace_id, "status": "draft"},
                    )
                    if self._on_workspace_linked:
                        try:
                            await self._on_workspace_linked(workspace_id)
                        except Exception:
                            logger.exception(
                                "on_workspace_linked failed after draft workspace {}",
                                workspace_id,
                            )
            if workspace_id is None:
                return
            if self._attached:
                return
            self.workspace_service.add_run(workspace_id, run_id)
            self.run_store.set_workspace(run_id, workspace_id=workspace_id, session_key=self.session_key)
            self.workspace_service.ensure_workspace_scoped_run_confirmed(workspace_id, run_id)
            if not self._context_snapshot_recorded:
                self.trace_store.append(
                    run_id,
                    "workspace_context_resolved",
                    {"workspace_id": workspace_id, "context_refs": self.workspace_service.build_context_snapshot(workspace_id)},
                )
                self._context_snapshot_recorded = True
            self.trace_store.append(
                run_id,
                "workspace_run_attached",
                {"workspace_id": workspace_id},
            )
            self._attached = True
        except Exception:
            logger.exception("TaskWorkspaceHook.before_execute_tools failed")

    async def after_iteration(self, context: AgentHookContext) -> None:
        if self.workspace_id is None:
            return
        try:
            self._capture_workflow_plan(context)
            if context.final_content and not self._result_recorded:
                run_id = self._run_id_getter()
                if run_id is not None:
                    if self._agent_loop is not None:
                        await self.workspace_service.record_result_async(
                            self.workspace_id,
                            run_id=run_id,
                            content=context.final_content,
                            user_input=self._latest_user_input(context.messages),
                            agent_loop=self._agent_loop,
                        )
                    else:
                        self.workspace_service.record_result(
                            self.workspace_id,
                            run_id=run_id,
                            content=context.final_content,
                            user_input=self._latest_user_input(context.messages),
                        )
                    self._result_recorded = True
            if (
                self.workspace_id
                and context.stop_reason == "completed"
                and not context.error
                and isinstance(context.final_content, str)
                and context.final_content.strip()
            ):
                try:
                    self.workspace_service.reconcile_execution_plan_todos_from_turn_transcript(
                        self.workspace_id,
                        context.messages,
                    )
                except Exception:
                    logger.exception(
                        "TaskWorkspaceHook reconcile_execution_plan_todos failed for {}",
                        self.workspace_id,
                    )
            run_id = self._run_id_getter()
            if run_id and self.workspace_id:
                self.workspace_service.ensure_workspace_scoped_run_confirmed(self.workspace_id, run_id)
                if self._agent_loop is not None:
                    await self.workspace_service.enrich_workspace_run_context_llm_summary(
                        self.workspace_id,
                        run_id,
                        self._agent_loop,
                    )
        except Exception:
            logger.exception("TaskWorkspaceHook.after_iteration failed")

    @staticmethod
    def _has_workspace_trigger(context: AgentHookContext) -> bool:
        filesystemish = frozenset({
            "grep",
            "glob",
            "list_dir",
            "read_file",
            "write_file",
            "edit_file",
            "write_chinese_document",
            "file_manage",
            "cron",
        })
        for tool_call in context.tool_calls:
            name = getattr(tool_call, "name", "") or ""
            if name in filesystemish:
                return True
            if name == "workflow" and isinstance(tool_call.arguments, dict):
                if tool_call.arguments.get("action") in {"plan_capabilities", "validate_plan"}:
                    return True
        return False

    async def _create_draft_workspace_async(self, context: AgentHookContext) -> str:
        latest = self._latest_user_input(context.messages)
        seed = build_user_turns_match_query_from_messages(
            context.messages, pending_user_text=latest
        ).strip() or latest
        if seed:
            similar = self.workspace_service.find_similar_active_workspace(seed)
            if similar is not None:
                try:
                    self.workspace_service.bootstrap_workspace(similar.id, latest or seed)
                except Exception:
                    logger.exception("TaskWorkspaceHook bootstrap failed for {}", similar.id)
                return similar.id
        title = (latest[:80] if latest else seed[:80]) or "Complex task"
        record = self.workspace_service.create(
            title=title,
            goal=seed or title,
            user_input=latest or seed,
            status="draft",
            session_key=self.session_key,
        )
        try:
            self.workspace_service.bootstrap_workspace(record.id, latest or seed)
        except Exception:
            logger.exception("TaskWorkspaceHook bootstrap failed for {}", record.id)
        wid = record.id
        fresh = self.workspace_service.get(wid) or record
        if self._agent_loop is not None:
            transcript = _workspace_title_transcript_for_llm(fresh)
            if len(transcript.strip()) >= 8:
                try:
                    suggested = await self.workspace_service.suggest_task_workspace_title_llm(
                        transcript,
                        self._agent_loop.provider,
                    )
                    if suggested:
                        self.workspace_service.update_fields(
                            wid, title=suggested, undo_label="AI 生成任务名称"
                        )
                except Exception:
                    logger.exception("TaskWorkspaceHook LLM workspace title failed for {}", wid)
        return wid

    @staticmethod
    def _latest_user_input(messages: list[dict[str, Any]]) -> str:
        for message in reversed(messages):
            if not isinstance(message, dict) or message.get("role") != "user":
                continue
            content = message.get("content")
            if isinstance(content, str):
                return content.strip()
        return ""

    def _capture_workflow_plan(self, context: AgentHookContext) -> None:
        for index, tool_call in enumerate(context.tool_calls):
            if tool_call.name != "workflow" or not isinstance(tool_call.arguments, dict):
                continue
            if tool_call.arguments.get("action") != "validate_plan":
                continue
            result = context.tool_results[index] if index < len(context.tool_results) else None
            payload = _parse_json_object(result)
            if not payload or payload.get("ok") is not True:
                continue
            plan = payload.get("plan")
            if isinstance(plan, dict):
                self.workspace_service.set_execution_plan(self.workspace_id or "", plan)
