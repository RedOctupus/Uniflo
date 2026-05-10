"""Agent hook for automatic Run and trace tracking."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from loguru import logger

from uniflo.agent.hook import AgentHook, AgentHookContext
from uniflo.runs.service import RunStore
from uniflo.trace.store import TraceStore


_INPUT_UNAVAILABLE = "(input unavailable)"
_MAX_SUMMARY_CHARS = 500
_RUNTIME_CONTEXT_TAG = "[Runtime Context "
_RUNTIME_CONTEXT_END = "[/Runtime Context]"


def _truncate(text: str, max_chars: int = _MAX_SUMMARY_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3] + "..."


def _summarize(value: Any, max_chars: int = _MAX_SUMMARY_CHARS) -> Any:
    """Return a compact JSON-safe summary for trace data."""
    if value is None or isinstance(value, bool | int | float):
        return value
    if isinstance(value, str):
        return _truncate(value, max_chars)
    if isinstance(value, dict):
        summary: dict[str, Any] = {}
        for index, (key, item) in enumerate(value.items()):
            if index >= 20:
                summary["..."] = f"{len(value) - index} more keys"
                break
            summary[str(key)] = _summarize(item, max_chars=160)
        return summary
    if isinstance(value, (list, tuple)):
        items = [_summarize(item, max_chars=160) for item in list(value)[:20]]
        if len(value) > 20:
            items.append(f"... {len(value) - 20} more items")
        return items
    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        return _truncate(str(value), max_chars)


def _extract_latest_user_input(messages: list[dict[str, Any]]) -> str:
    for message in reversed(messages):
        if not isinstance(message, dict) or message.get("role") != "user":
            continue
        content = message.get("content")
        if isinstance(content, str) and content.strip():
            text = content
            if text.startswith(_RUNTIME_CONTEXT_TAG):
                end_pos = text.find(_RUNTIME_CONTEXT_END)
                if end_pos >= 0:
                    text = text[end_pos + len(_RUNTIME_CONTEXT_END) :].lstrip()
            return text if text.strip() else _INPUT_UNAVAILABLE
        return _INPUT_UNAVAILABLE
    return _INPUT_UNAVAILABLE


def _is_skill_read(tool_name: str, arguments: dict[str, Any]) -> bool:
    if tool_name != "read_file":
        return False
    for value in arguments.values():
        if not isinstance(value, str):
            continue
        normalized = value.replace("\\", "/")
        if "/skills/" in normalized and normalized.endswith("/SKILL.md"):
            return True
        path = Path(normalized)
        if len(path.parts) >= 3 and "skills" in path.parts and path.name == "SKILL.md":
            return True
    return False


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


class RunTrackingHook(AgentHook):
    """Create one Run per user request when the agent first executes tools."""

    def __init__(
        self,
        *,
        run_store: RunStore,
        trace_store: TraceStore,
        workspace_id: str | None = None,
        session_key: str | None = None,
    ) -> None:
        super().__init__(reraise=False)
        self.run_store = run_store
        self.trace_store = trace_store
        self.workspace_id = workspace_id
        self.session_key = session_key
        self.run_id: str | None = None
        self._finalized = False

    def _ensure_run(self, context: AgentHookContext) -> str:
        if self.run_id is not None:
            return self.run_id
        input_text = _extract_latest_user_input(context.messages)
        record = self.run_store.create(
            input_text,
            workspace_id=self.workspace_id,
            session_key=self.session_key,
        )
        self.run_id = record.id
        self.run_store.update(record.id, status="running")
        self.trace_store.append(
            record.id,
            "run_created",
            {
                "input": input_text,
                "workspace_id": self.workspace_id,
                "session_key": self.session_key,
            },
        )
        return record.id

    async def before_execute_tools(self, context: AgentHookContext) -> None:
        if not context.tool_calls:
            return
        try:
            run_id = self._ensure_run(context)
            if context.tool_call_guard.get("type") == "asset_search_prioritized":
                self.trace_store.append(
                    run_id,
                    "asset_search_prioritized",
                    {
                        "iteration": context.iteration,
                        "guard_kind": _summarize(
                            context.tool_call_guard.get("guard_kind")
                        ),
                        "deferred_tool_count": _summarize(
                            context.tool_call_guard.get("deferred_tool_count")
                        ),
                        "deferred_tool_names": _summarize(
                            context.tool_call_guard.get("deferred_tool_names")
                        ),
                    },
                )
            planned = []
            for tool_call in context.tool_calls:
                arguments = dict(tool_call.arguments or {})
                planned.append(
                    {
                        "id": tool_call.id,
                        "name": tool_call.name,
                        "arguments": _summarize(arguments),
                    }
                )
                if _is_skill_read(tool_call.name, arguments):
                    self.trace_store.append(
                        run_id,
                        "skill_read_planned",
                        {
                            "tool_call_id": tool_call.id,
                            "name": tool_call.name,
                            "arguments": _summarize(arguments),
                        },
                    )
            self.trace_store.append(
                run_id,
                "tool_calls_planned",
                {"iteration": context.iteration, "tool_calls": planned},
            )
        except Exception:
            logger.exception("RunTrackingHook.before_execute_tools failed")

    async def after_iteration(self, context: AgentHookContext) -> None:
        if self.run_id is None:
            return
        try:
            if context.error:
                self.run_store.update(
                    self.run_id,
                    status="failed",
                    output=context.final_content,
                    error=context.error,
                )
                self.trace_store.append(
                    self.run_id,
                    "run_failed",
                    {"error": _summarize(context.error), "output": _summarize(context.final_content)},
                )
                self._finalized = True
                return

            if not context.tool_calls and not context.tool_results and not context.tool_events:
                return
            finished = []
            max_len = max(len(context.tool_calls), len(context.tool_results), len(context.tool_events))
            for index in range(max_len):
                tool_call = context.tool_calls[index] if index < len(context.tool_calls) else None
                event = context.tool_events[index] if index < len(context.tool_events) else {}
                result = context.tool_results[index] if index < len(context.tool_results) else None
                item = {
                    "id": getattr(tool_call, "id", None),
                    "name": getattr(tool_call, "name", None) or event.get("name"),
                    "status": event.get("status"),
                    "detail": _summarize(event.get("detail")),
                    "result": _summarize(result),
                }
                if isinstance(result, str) and result.startswith("Error"):
                    item["error"] = _summarize(result)
                finished.append(item)
                if (
                    getattr(tool_call, "name", None) == "workflow"
                    and event.get("status") == "ok"
                    and isinstance(getattr(tool_call, "arguments", None), dict)
                ):
                    self._append_workflow_trace_event(tool_call.arguments, result)
            self.trace_store.append(
                self.run_id,
                "tool_calls_finished",
                {"iteration": context.iteration, "tool_results": finished},
            )
        except Exception:
            logger.exception("RunTrackingHook.after_iteration failed")

    def _append_workflow_trace_event(self, arguments: dict[str, Any], result: Any) -> None:
        if self.run_id is None:
            return
        payload = _parse_json_object(result)
        if not payload or payload.get("ok") is not True:
            return

        action = arguments.get("action")
        if action == "validate_plan":
            plan = payload.get("plan")
            if not isinstance(plan, dict):
                return
            self.trace_store.append(
                self.run_id,
                "workflow_planned",
                {
                    "title": _summarize(plan.get("title")),
                    "goal": _summarize(plan.get("goal")),
                    "steps": _summarize(plan.get("steps")),
                },
            )
            return

        if action == "render_second_level_skill":
            self.trace_store.append(
                self.run_id,
                "workflow_app_rendered",
                {
                    "name": _summarize(arguments.get("name")),
                    "path": _summarize(payload.get("path")),
                    "level": 2,
                    "kind": "workflow_app",
                },
            )

    def finalize_content(self, context: AgentHookContext, content: str | None) -> str | None:
        if self.run_id is None or self._finalized or not content:
            return content
        try:
            self.run_store.update(self.run_id, status="succeeded", output=content, error=None)
            self.trace_store.append(self.run_id, "run_succeeded", {"output": _summarize(content)})
            self._finalized = True
        except Exception:
            logger.exception("RunTrackingHook.finalize_content failed")
        return content

    def finalize_cancelled(self) -> None:
        """Mark an already-created run as cancelled without creating a new run."""
        if self.run_id is None or self._finalized:
            return
        try:
            self.run_store.update(self.run_id, status="cancelled", output=None, error="Cancelled")
            self.trace_store.append(self.run_id, "run_cancelled", {"error": "Cancelled"})
            self._finalized = True
        except Exception:
            logger.exception("RunTrackingHook.finalize_cancelled failed")
