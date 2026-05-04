"""Agent hook for best-effort Application asset indexing."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from loguru import logger

from uniflo.agent.hook import AgentHook, AgentHookContext
from uniflo.assets.service import AssetService
from uniflo.trace.store import TraceEvent, TraceStore


class ApplicationAssetHook(AgentHook):
    """Observe saved second-level workflow apps and index them as assets."""

    def __init__(
        self,
        *,
        workspace: Path,
        trace_store: TraceStore,
        asset_service: AssetService,
        run_id_getter: Callable[[], str | None],
    ) -> None:
        super().__init__(reraise=False)
        self.workspace = workspace.resolve()
        self.trace_store = trace_store
        self.asset_service = asset_service
        self._run_id_getter = run_id_getter

    async def after_iteration(self, context: AgentHookContext) -> None:
        run_id = self._run_id_getter()
        if run_id is None:
            return
        try:
            rendered_event = self._latest_workflow_app_rendered(run_id)
            if rendered_event is None:
                return
            for index, tool_call in enumerate(context.tool_calls):
                if getattr(tool_call, "name", None) != "write_file":
                    continue
                event = context.tool_events[index] if index < len(context.tool_events) else {}
                if event.get("status") != "ok":
                    continue
                relative_path = self._second_level_skill_relative_path(
                    getattr(tool_call, "arguments", None),
                )
                if relative_path is None:
                    continue
                name = Path(relative_path).parent.name
                self.asset_service.create_application_asset(
                    name=name,
                    path=relative_path,
                    source_run_id=run_id,
                    source_trace_event_id=rendered_event.id,
                    metadata={"kind": "workflow_app", "level": 2},
                )
        except Exception:
            logger.exception("ApplicationAssetHook failed; continuing without asset index update")

    def _latest_workflow_app_rendered(self, run_id: str) -> TraceEvent | None:
        events = [
            event
            for event in self.trace_store.list_for_run(run_id)
            if event.type == "workflow_app_rendered"
        ]
        return events[-1] if events else None

    def _second_level_skill_relative_path(self, arguments: Any) -> str | None:
        if not isinstance(arguments, dict):
            return None
        raw_path = arguments.get("path")
        if not isinstance(raw_path, str) or not raw_path.strip():
            return None
        path = Path(raw_path).expanduser()
        if not path.is_absolute():
            path = self.workspace / path
        try:
            relative = path.resolve().relative_to(self.workspace)
        except ValueError:
            return None

        parts = relative.parts
        if len(parts) != 4:
            return None
        if parts[0] != "skills" or parts[1] != "second_level" or parts[3] != "SKILL.md":
            return None
        if not parts[2]:
            return None
        return relative.as_posix()
