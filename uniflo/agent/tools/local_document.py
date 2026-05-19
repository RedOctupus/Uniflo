"""Tools for applying workspace document results back to local files."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from uniflo.agent.tool_access import (
    AccessRequestInterrupt,
    grant_allows,
    is_file_locked_error,
    make_file_blocked_interrupt,
)
from uniflo.agent.tools.base import tool_parameters
from uniflo.agent.tools.filesystem import _FsTool
from uniflo.agent.tools.schema import StringSchema, tool_parameters_schema


@tool_parameters(
    tool_parameters_schema(
        source_path=StringSchema("Workspace file containing the result to apply"),
        target_path=StringSchema("Local destination file"),
        mode=StringSchema(
            "Apply mode: replace | append | save_as",
            enum=("replace", "append", "save_as"),
        ),
        required=["source_path", "target_path", "mode"],
    )
)
class LocalDocumentApplyTool(_FsTool):
    """Apply a workspace-generated document/result back to a local path after user authorization."""

    @property
    def name(self) -> str:
        return "local_document_apply"

    @property
    def description(self) -> str:
        return (
            "Preferred tool for saving, replacing, or appending a workspace-generated result "
            "back to Desktop, Documents, Downloads, or another local destination. "
            "Use this instead of exec/shell commands when a generated PDF, DOCX, report, "
            "or edited document needs to be placed back on the user's computer. "
            "Modes: replace overwrites an existing local file, append appends bytes, save_as creates a new file."
        )

    @property
    def exclusive(self) -> bool:
        return True

    async def execute(
        self,
        source_path: str | None = None,
        target_path: str | None = None,
        mode: str = "replace",
        **kwargs: Any,
    ) -> str:
        if not source_path or not target_path:
            return "Error: source_path and target_path are required"
        if mode not in {"replace", "append", "save_as"}:
            return "Error: mode must be replace, append, or save_as"
        if self._workspace is None:
            return "Error: local_document_apply requires a workspace"

        session_key = kwargs.get("_runtime_session_key")
        grant = kwargs.get("_access_grant")
        src = Path(source_path).expanduser()
        if not src.is_absolute():
            src = self._workspace / src
        src = src.resolve(strict=False)
        try:
            src.relative_to(self._workspace.resolve())
        except ValueError:
            return "Error: source_path must be inside the workspace"
        if not src.is_file():
            return f"Error: source_path not found or not a file: {source_path}"

        target = Path(target_path).expanduser().resolve(strict=False)
        if self._access_policy is not None:
            decision = self._access_policy.check_path("write", target)
            if not decision.allowed:
                if not grant_allows(grant, tool_name=self.name, operation="write", path=target):
                    active_grant = (
                        self._tool_access_service.active_grant_for(
                            session_key=session_key,
                            tool_name=self.name,
                            operation=mode,
                            path=target,
                            context={"mode": mode, "source_path": str(src), "target_path": str(target)},
                        )
                        if decision.requestable and self._tool_access_service is not None
                        else None
                    )
                    if active_grant:
                        grant = active_grant
                    else:
                        if decision.requestable and self._tool_access_service is not None:
                            request = self._tool_access_service.make_request(
                                session_key=session_key,
                                tool_name=self.name,
                                operation=mode,
                                paths=[target],
                                reason=decision.reason,
                                matched_rule=decision.matched_rule,
                                context={
                                    "mode": mode,
                                    "source_path": str(src),
                                    "target_path": str(target),
                                    "operations": [{"action": mode, "source": str(target), "dest": str(src)}],
                                },
                            )
                            raise AccessRequestInterrupt(request)
                        return f"Error: {decision.error_message()}"

        if mode == "save_as" and target.exists():
            return "Error: save_as target already exists; use replace to overwrite"
        if mode in {"replace", "append"} and target.exists() and target.is_dir():
            return "Error: target_path is a directory"

        snapshot_id: str | None = None
        if grant and self._tool_access_service is not None:
            action = "replace" if mode in {"replace", "append"} else "copy"
            try:
                payload = self._tool_access_service.snapshots.create_snapshot(
                    tool_name=self.name,
                    operation=mode,
                    operations=[{"action": action, "source": str(target), "dest": str(src)}],
                    grant_id=str(grant.get("grant_id")) if isinstance(grant, dict) and grant.get("grant_id") else None,
                )
                snapshot_id = str(payload.get("snapshot_id") or "")
            except Exception:
                snapshot_id = None

        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            if mode == "append":
                with target.open("ab") as out:
                    out.write(src.read_bytes())
            else:
                shutil.copy2(src, target)
        except OSError as exc:
            if grant and is_file_locked_error(exc):
                raise make_file_blocked_interrupt(
                    session_key=session_key,
                    tool_name=self.name,
                    operation=mode,
                    path=target,
                    error=exc,
                    context={
                        "mode": mode,
                        "source_path": str(src),
                        "target_path": str(target),
                    },
                )
            return f"Error: local document apply failed: {exc}"

        suffix = f" (snapshot: {snapshot_id})" if snapshot_id else ""
        return f"Applied workspace file to local path with mode={mode}: {src} -> {target}{suffix}"
