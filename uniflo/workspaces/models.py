"""Models for task workspaces."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

WorkspaceStatus = Literal["draft", "active", "completed", "archived"]
ContextRefType = Literal["asset", "memory", "run", "library"]
ContextRefStatus = Literal["recommended", "confirmed", "rejected"]
TodoStatus = Literal["pending", "in_progress", "done", "blocked"]


@dataclass(slots=True)
class ContextRef:
    """A workspace reference to data owned by another domain."""

    id: str
    kind: ContextRefType
    ref_id: str
    status: ContextRefStatus
    title: str | None = None
    description: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ContextRef":
        metadata = data.get("metadata")
        return cls(
            id=str(data["id"]),
            kind=data["kind"],
            ref_id=str(data.get("ref_id") or ""),
            status=data.get("status", "recommended"),
            title=data.get("title"),
            description=data.get("description"),
            metadata=metadata if isinstance(metadata, dict) else {},
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
        )


@dataclass(slots=True)
class TodoItem:
    """An action item extracted from a workspace execution plan."""

    id: str
    title: str
    status: TodoStatus = "pending"
    source: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TodoItem":
        metadata = data.get("metadata")
        return cls(
            id=str(data["id"]),
            title=str(data.get("title") or ""),
            status=data.get("status", "pending"),
            source=data.get("source"),
            metadata=metadata if isinstance(metadata, dict) else {},
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
        )


@dataclass(slots=True)
class ResultRef:
    """A workspace reference to an execution result."""

    id: str
    kind: str
    ref_id: str
    title: str | None = None
    description: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ResultRef":
        metadata = data.get("metadata")
        return cls(
            id=str(data["id"]),
            kind=str(data.get("kind") or "run"),
            ref_id=str(data.get("ref_id") or ""),
            title=data.get("title"),
            description=data.get("description"),
            metadata=metadata if isinstance(metadata, dict) else {},
            created_at=str(data.get("created_at") or ""),
        )


@dataclass(slots=True)
class TaskWorkspaceRecord:
    """A complex-task control record.

    The workspace owns task organization only. Files, memories, and runs remain
    in their own domains and are referenced by id.
    """

    id: str
    title: str
    goal: str
    user_input: str
    status: WorkspaceStatus
    context_refs: list[ContextRef]
    run_ids: list[str]
    session_key: str | None
    execution_plan: dict[str, Any] | None
    todos: list[TodoItem]
    result_refs: list[ResultRef]
    metadata: dict[str, Any]
    created_at: str
    updated_at: str
    locked_root_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["context_refs"] = [item.to_dict() for item in self.context_refs]
        data["todos"] = [item.to_dict() for item in self.todos]
        data["result_refs"] = [item.to_dict() for item in self.result_refs]
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TaskWorkspaceRecord":
        raw_context = data.get("context_refs")
        raw_todos = data.get("todos")
        raw_results = data.get("result_refs")
        raw_runs = data.get("run_ids")
        metadata = data.get("metadata")
        execution_plan = data.get("execution_plan")
        locked_root_id = data.get("locked_root_id")
        return cls(
            id=str(data["id"]),
            title=str(data.get("title") or ""),
            goal=str(data.get("goal") or ""),
            user_input=str(data.get("user_input") or ""),
            status=data.get("status", "draft"),
            context_refs=[
                ContextRef.from_dict(item)
                for item in raw_context or []
                if isinstance(item, dict) and item.get("id")
            ],
            run_ids=[str(item) for item in raw_runs or [] if item],
            session_key=data.get("session_key"),
            execution_plan=execution_plan if isinstance(execution_plan, dict) else None,
            todos=[
                TodoItem.from_dict(item)
                for item in raw_todos or []
                if isinstance(item, dict) and item.get("id")
            ],
            result_refs=[
                ResultRef.from_dict(item)
                for item in raw_results or []
                if isinstance(item, dict) and item.get("id")
            ],
            metadata=metadata if isinstance(metadata, dict) else {},
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
            locked_root_id=locked_root_id,
        )
