"""JSON store for task workspaces."""

from __future__ import annotations

import copy
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from uniflo.data.json_store import read_json, write_json
from uniflo.workspaces.models import TaskWorkspaceRecord

_UNDO_STACK_KEY = "_undo_stack"
_MAX_UNDO_ENTRIES = 25


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_workspace_id() -> str:
    return f"ws_{uuid.uuid4().hex[:12]}"


def _strip_undo_from_snapshot(data: dict) -> dict:
    """Deep copy workspace dict and drop undo stack from embedded metadata (snapshot payload)."""
    out = copy.deepcopy(data)
    meta = out.get("metadata")
    if isinstance(meta, dict):
        out["metadata"] = {k: v for k, v in meta.items() if k != _UNDO_STACK_KEY}
    return out


def _norm_undo_compare(data: dict) -> dict:
    """Normalize for equality check (ignore updated_at and undo stack)."""
    x = copy.deepcopy(data)
    x.pop("updated_at", None)
    meta = x.get("metadata")
    if isinstance(meta, dict):
        x["metadata"] = {k: v for k, v in meta.items() if k != _UNDO_STACK_KEY}
    return x


def _make_undo_entry(state: dict, label: str | None, *, at: str | None = None) -> dict[str, Any]:
    return {"t": at or utc_now(), "label": label or "保存更改", "state": state}


def _undo_entry_state(entry: Any) -> dict[str, Any]:
    if isinstance(entry, dict) and "state" in entry and isinstance(entry["state"], dict):
        return copy.deepcopy(entry["state"])
    if isinstance(entry, dict) and "id" in entry:
        return copy.deepcopy(entry)
    raise TypeError(f"bad undo stack entry: {type(entry)!r}")


def _undo_entry_meta(entry: Any) -> tuple[str | None, str]:
    if isinstance(entry, dict) and "state" in entry:
        t = entry.get("t")
        lab = entry.get("label")
        return (t if isinstance(t, str) else None, str(lab) if lab else "历史记录")
    return (None, "历史记录")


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

    def delete(self, workspace_id: str) -> None:
        records = self._read_all()
        kept = [record for record in records if record.id != workspace_id]
        if len(kept) == len(records):
            raise KeyError(workspace_id)
        self._write_all(kept)

    def update(
        self,
        workspace_id: str,
        mutator: Callable[[TaskWorkspaceRecord], TaskWorkspaceRecord],
        *,
        record_undo: bool = True,
        undo_label: str | None = None,
    ) -> TaskWorkspaceRecord:
        records = self._read_all()
        for index, record in enumerate(records):
            if record.id != workspace_id:
                continue
            pre_snap = _strip_undo_from_snapshot(record.to_dict())
            updated = mutator(record)
            updated.updated_at = utc_now()
            if record_undo and _norm_undo_compare(pre_snap) != _norm_undo_compare(updated.to_dict()):
                stack = list(updated.metadata.get(_UNDO_STACK_KEY) or [])
                stack.append(_make_undo_entry(pre_snap, undo_label))
                stack = stack[-_MAX_UNDO_ENTRIES:]
                meta = dict(updated.metadata)
                meta[_UNDO_STACK_KEY] = stack
                updated.metadata = meta
            records[index] = updated
            self._write_all(records)
            return updated
        raise KeyError(workspace_id)

    def undo_history_preview(self, workspace_id: str) -> list[dict[str, Any]]:
        """Newest undo points first. ``steps_back`` is the value to pass to ``undo_to_steps``."""
        record = self.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)
        stack = list(record.metadata.get(_UNDO_STACK_KEY) or [])
        out: list[dict[str, Any]] = []
        for i in range(len(stack) - 1, -1, -1):
            t, label = _undo_entry_meta(stack[i])
            steps_back = len(stack) - i
            out.append({"steps_back": steps_back, "label": label, "at": t})
        return out

    def undo_to_steps(self, workspace_id: str, steps_back: int) -> TaskWorkspaceRecord:
        """Restore workspace to the snapshot recorded ``steps_back`` steps ago (1 = latest backup)."""
        if steps_back < 1:
            raise ValueError("invalid_steps_back")
        records = self._read_all()
        for index, record in enumerate(records):
            if record.id != workspace_id:
                continue
            stack = list(record.metadata.get(_UNDO_STACK_KEY) or [])
            if steps_back > len(stack):
                raise ValueError("nothing_to_undo")
            target = stack[-steps_back]
            state_dict = _undo_entry_state(target)
            new_stack = stack[:-steps_back]
            restored = TaskWorkspaceRecord.from_dict(state_dict)
            meta = dict(restored.metadata)
            meta[_UNDO_STACK_KEY] = new_stack
            restored.metadata = meta
            restored.updated_at = utc_now()
            records[index] = restored
            self._write_all(records)
            return restored
        raise KeyError(workspace_id)

    def undo(self, workspace_id: str) -> TaskWorkspaceRecord:
        """Restore the workspace to the previous snapshot from the local undo stack."""
        return self.undo_to_steps(workspace_id, 1)

    def append_undo_snapshot(
        self, workspace_id: str, snapshot: dict, *, label: str | None = None
    ) -> TaskWorkspaceRecord:
        """Append a pre-mutation snapshot without running a mutator (used after batched internal updates)."""
        records = self._read_all()
        for index, record in enumerate(records):
            if record.id != workspace_id:
                continue
            stack = list(record.metadata.get(_UNDO_STACK_KEY) or [])
            stack.append(_make_undo_entry(snapshot, label))
            stack = stack[-_MAX_UNDO_ENTRIES:]
            meta = dict(record.metadata)
            meta[_UNDO_STACK_KEY] = stack
            record.metadata = meta
            record.updated_at = utc_now()
            records[index] = record
            self._write_all(records)
            return record
        raise KeyError(workspace_id)

    def lock_root(self, workspace_id: str, root_id: str) -> TaskWorkspaceRecord:
        """Lock the workspace to a specific resource root directory."""
        return self.update(
            workspace_id,
            lambda record: TaskWorkspaceRecord(
                id=record.id,
                title=record.title,
                goal=record.goal,
                user_input=record.user_input,
                status=record.status,
                context_refs=record.context_refs,
                run_ids=record.run_ids,
                session_key=record.session_key,
                execution_plan=record.execution_plan,
                todos=record.todos,
                result_refs=record.result_refs,
                metadata=record.metadata,
                created_at=record.created_at,
                updated_at=record.updated_at,
                locked_root_id=root_id,
            ),
            undo_label="锁定资源目录",
        )

    def unlock_root(self, workspace_id: str) -> TaskWorkspaceRecord:
        """Unlock the workspace to allow changing resource root directory."""
        return self.update(
            workspace_id,
            lambda record: TaskWorkspaceRecord(
                id=record.id,
                title=record.title,
                goal=record.goal,
                user_input=record.user_input,
                status=record.status,
                context_refs=record.context_refs,
                run_ids=record.run_ids,
                session_key=record.session_key,
                execution_plan=record.execution_plan,
                todos=record.todos,
                result_refs=record.result_refs,
                metadata=record.metadata,
                created_at=record.created_at,
                updated_at=record.updated_at,
                locked_root_id=None,
            ),
            undo_label="解锁资源目录",
        )
