"""Agent hook for task workspace bookkeeping."""

from __future__ import annotations

import json
from typing import Any, Callable

from loguru import logger

from uniflo.agent.hook import AgentHook, AgentHookContext
from uniflo.runs.service import RunStore
from uniflo.trace.store import TraceStore
from uniflo.workspaces.service import TaskWorkspaceService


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
    ) -> None:
        super().__init__(reraise=False)
        self.workspace_service = workspace_service
        self.run_store = run_store
        self.trace_store = trace_store
        self._run_id_getter = run_id_getter
        self.workspace_id = workspace_id
        self.session_key = session_key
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
                workspace_id = self._create_draft_workspace(context)
                self.workspace_id = workspace_id
                self.trace_store.append(
                    run_id,
                    "workspace_created",
                    {"workspace_id": workspace_id, "status": "draft"},
                )
            if workspace_id is None:
                return
            if self._attached:
                return
            self.workspace_service.add_run(workspace_id, run_id)
            self.run_store.set_workspace(run_id, workspace_id=workspace_id, session_key=self.session_key)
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
                    self.workspace_service.record_result(
                        self.workspace_id,
                        run_id=run_id,
                        content=context.final_content,
                        user_input=self._latest_user_input(context.messages),
                    )
                    self._result_recorded = True
        except Exception:
            logger.exception("TaskWorkspaceHook.after_iteration failed")

    @staticmethod
    def _has_workspace_trigger(context: AgentHookContext) -> bool:
        for tool_call in context.tool_calls:
            if tool_call.name != "workflow" or not isinstance(tool_call.arguments, dict):
                continue
            if tool_call.arguments.get("action") in {"plan_capabilities", "validate_plan"}:
                return True
        return False

    def _create_draft_workspace(self, context: AgentHookContext) -> str:
        user_input = self._latest_user_input(context.messages)
        title = user_input[:80] or "Complex task"
        record = self.workspace_service.create(
            title=title,
            goal=user_input,
            user_input=user_input,
            status="draft",
            session_key=self.session_key,
        )
        return record.id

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
