"""JSON store for task workspaces."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from uniflo.data.json_store import read_json, write_json
from uniflo.workspaces.models import TaskWorkspaceRecord


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_workspace_id() -> str:
    return f"ws_{uuid.uuid4().hex[:12]}"


class TaskWorkspaceStore:
    """Workspace-scoped JSON store for complex-task workspaces."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _read_all(self) -> list[TaskWorkspaceRecord]:
        raw = read_json(self.path, [])
        if not isinstance(raw, list):
            return []
        records: list[TaskWorkspaceRecord] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            try:
                records.append(TaskWorkspaceRecord.from_dict(item))
            except (KeyError, TypeError, ValueError):
                continue
        return records

    def _write_all(self, records: list[TaskWorkspaceRecord]) -> None:
        write_json(self.path, [record.to_dict() for record in records])

    def create(
        self,
        *,
        title: str,
        goal: str,
        user_input: str,
        status: str = "active",
        session_key: str | None = None,
    ) -> TaskWorkspaceRecord:
        now = utc_now()
        record = TaskWorkspaceRecord(
            id=new_workspace_id(),
            title=title,
            goal=goal,
            user_input=user_input,
            status=status,  # type: ignore[arg-type]
            context_refs=[],
            run_ids=[],
            session_key=session_key,
            execution_plan=None,
            todos=[],
            result_refs=[],
            metadata={},
            created_at=now,
            updated_at=now,
        )
        records = self._read_all()
        records.append(record)
        self._write_all(records)
        return record

    def get(self, workspace_id: str) -> TaskWorkspaceRecord | None:
        for record in self._read_all():
            if record.id == workspace_id:
                return record
        return None

    def list(self) -> list[TaskWorkspaceRecord]:
        return sorted(self._read_all(), key=lambda item: item.updated_at, reverse=True)

    def update(
        self,
        workspace_id: str,
        mutator: Callable[[TaskWorkspaceRecord], TaskWorkspaceRecord],
    ) -> TaskWorkspaceRecord:
        records = self._read_all()
        for index, record in enumerate(records):
            if record.id != workspace_id:
                continue
            updated = mutator(record)
            updated.updated_at = utc_now()
            records[index] = updated
            self._write_all(records)
            return updated
        raise KeyError(workspace_id)
