"""Models for persisted Uniflo runs."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

RunStatus = Literal["created", "running", "succeeded", "failed", "cancelled"]


@dataclass(slots=True)
class RunRecord:
    """Minimum persisted run record."""

    id: str
    status: RunStatus
    input: str
    output: str | None
    error: str | None
    workspace_id: str | None
    session_key: str | None
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "RunRecord":
        return cls(
            id=str(data["id"]),
            status=data["status"],
            input=str(data.get("input") or ""),
            output=data.get("output"),
            error=data.get("error"),
            workspace_id=data.get("workspace_id"),
            session_key=data.get("session_key"),
            created_at=str(data["created_at"]),
            updated_at=str(data["updated_at"]),
        )
