"""Service layer for task workspaces."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from uniflo.assets.service import AssetService
from uniflo.assets.store import AssetStore
from uniflo.runs.service import RunStore
from uniflo.workspaces.models import ContextRef, ResultRef, TaskWorkspaceRecord, TodoItem
from uniflo.workspaces.store import TaskWorkspaceStore, utc_now


def _new_ref_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _clean_text(value: Any, fallback: str = "") -> str:
    text = " ".join(str(value or "").split())
    return text or fallback


class TaskWorkspaceService:
    """Operations for complex-task workspaces."""

    def __init__(
        self,
        *,
        store: TaskWorkspaceStore,
        run_store: RunStore | None = None,
        asset_service: AssetService | None = None,
    ) -> None:
        self.store = store
        self.run_store = run_store
        self.asset_service = asset_service

    @classmethod
    def for_runtime_workspace(cls, workspace: Path) -> "TaskWorkspaceService":
        return cls(
            store=TaskWorkspaceStore(workspace / "workspaces" / "workspaces.json"),
            run_store=RunStore(workspace / "runs" / "runs.json"),
            asset_service=AssetService(AssetStore(workspace / "assets" / "assets.json")),
        )

    def create(
        self,
        *,
        title: str,
        goal: str,
        user_input: str,
        status: str = "active",
        session_key: str | None = None,
    ) -> TaskWorkspaceRecord:
        return self.store.create(
            title=_clean_text(title, "Untitled workspace"),
            goal=_clean_text(goal),
            user_input=_clean_text(user_input),
            status=status,
            session_key=session_key,
        )

    def get(self, workspace_id: str) -> TaskWorkspaceRecord | None:
        return self.store.get(workspace_id)

    def list(self) -> list[TaskWorkspaceRecord]:
        return self.store.list()

    def update_fields(self, workspace_id: str, **fields: Any) -> TaskWorkspaceRecord:
        allowed = {"title", "goal", "user_input", "status", "session_key", "metadata"}

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            for key, value in fields.items():
                if key not in allowed:
                    continue
                if key == "metadata":
                    if isinstance(value, dict):
                        record.metadata = dict(value)
                    continue
                if value is not None:
                    setattr(record, key, value)
            return record

        return self.store.update(workspace_id, _mutate)

    def add_context_ref(
        self,
        workspace_id: str,
        *,
        kind: str,
        ref_id: str,
        status: str = "recommended",
        title: str | None = None,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> TaskWorkspaceRecord:
        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            for existing in record.context_refs:
                if existing.kind == kind and existing.ref_id == ref_id:
                    existing.status = status  # type: ignore[assignment]
                    existing.title = title if title is not None else existing.title
                    existing.description = (
                        description if description is not None else existing.description
                    )
                    if metadata is not None:
                        existing.metadata = dict(metadata)
                    existing.updated_at = now
                    return record
            record.context_refs.append(
                ContextRef(
                    id=_new_ref_id("ctx"),
                    kind=kind,  # type: ignore[arg-type]
                    ref_id=ref_id,
                    status=status,  # type: ignore[arg-type]
                    title=title,
                    description=description,
                    metadata=dict(metadata or {}),
                    created_at=now,
                    updated_at=now,
                )
            )
            return record

        return self.store.update(workspace_id, _mutate)

    def set_context_status(
        self,
        workspace_id: str,
        context_ref_id: str,
        status: str,
    ) -> TaskWorkspaceRecord:
        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            for ref in record.context_refs:
                if ref.id == context_ref_id:
                    ref.status = status  # type: ignore[assignment]
                    ref.updated_at = utc_now()
                    return record
            raise KeyError(context_ref_id)

        return self.store.update(workspace_id, _mutate)

    def add_run(self, workspace_id: str, run_id: str) -> TaskWorkspaceRecord:
        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if run_id not in record.run_ids:
                record.run_ids.append(run_id)
            return record

        return self.store.update(workspace_id, _mutate)

    def set_execution_plan(
        self,
        workspace_id: str,
        plan: dict[str, Any],
    ) -> TaskWorkspaceRecord:
        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            record.execution_plan = dict(plan)
            todos: list[TodoItem] = []
            raw_steps = plan.get("steps")
            if isinstance(raw_steps, list):
                for step in raw_steps:
                    if not isinstance(step, dict):
                        continue
                    step_id = _clean_text(step.get("id"), _new_ref_id("step"))
                    title = _clean_text(step.get("expected_output") or step.get("name"), step_id)
                    todos.append(
                        TodoItem(
                            id=f"todo_{step_id}",
                            title=title,
                            status="pending",
                            source="execution_plan",
                            metadata={"step_id": step_id, "kind": step.get("kind"), "name": step.get("name")},
                            created_at=now,
                            updated_at=now,
                        )
                    )
            if todos:
                record.todos = todos
            return record

        return self.store.update(workspace_id, _mutate)

    def add_todo(
        self,
        workspace_id: str,
        *,
        title: str,
        status: str = "pending",
        source: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> TaskWorkspaceRecord:
        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            record.todos.append(
                TodoItem(
                    id=_new_ref_id("todo"),
                    title=_clean_text(title, "Untitled todo"),
                    status=status,  # type: ignore[arg-type]
                    source=source,
                    metadata=dict(metadata or {}),
                    created_at=now,
                    updated_at=now,
                )
            )
            return record

        return self.store.update(workspace_id, _mutate)

    def update_todo(self, workspace_id: str, todo_id: str, **fields: Any) -> TaskWorkspaceRecord:
        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            for todo in record.todos:
                if todo.id != todo_id:
                    continue
                if "title" in fields and fields["title"] is not None:
                    todo.title = _clean_text(fields["title"], todo.title)
                if "status" in fields and fields["status"] is not None:
                    todo.status = fields["status"]
                if "metadata" in fields and isinstance(fields["metadata"], dict):
                    todo.metadata = dict(fields["metadata"])
                todo.updated_at = utc_now()
                return record
            raise KeyError(todo_id)

        return self.store.update(workspace_id, _mutate)

    def add_result_ref(
        self,
        workspace_id: str,
        *,
        kind: str,
        ref_id: str,
        title: str | None = None,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> TaskWorkspaceRecord:
        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if any(ref.kind == kind and ref.ref_id == ref_id for ref in record.result_refs):
                return record
            record.result_refs.append(
                ResultRef(
                    id=_new_ref_id("res"),
                    kind=kind,
                    ref_id=ref_id,
                    title=title,
                    description=description,
                    metadata=dict(metadata or {}),
                    created_at=now,
                )
            )
            return record

        return self.store.update(workspace_id, _mutate)

    def build_confirmed_context_summary(self, workspace_id: str, limit: int = 20) -> str:
        record = self.get(workspace_id)
        if record is None:
            return ""
        lines: list[str] = []
        for ref in record.context_refs:
            if ref.status != "confirmed":
                continue
            fields = [f"kind={ref.kind}", f"ref_id={ref.ref_id}"]
            if ref.title:
                fields.append(f"title={ref.title}")
            if ref.description:
                fields.append(f"description={ref.description}")
            if ref.kind == "asset" and self.asset_service is not None:
                asset = self.asset_service.get(ref.ref_id)
                if asset:
                    fields.append(f"asset_type={asset.get('type')}")
                    fields.append(f"path={asset.get('path')}")
            lines.append("- " + "; ".join(fields))
            if len(lines) >= limit:
                break
        return "\n".join(lines)
