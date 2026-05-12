"""Types for persisted Uniflo assets."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

AssetType = Literal["application", "file"]


@dataclass(slots=True)
class AssetRecord:
    """Minimum record stored in the workspace asset index."""

    id: str
    type: AssetType
    title: str
    description: str | None
    path: str
    source_run_id: str | None
    source_trace_event_id: str | None
    metadata: dict[str, Any]
    created_at: str
    updated_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AssetRecord":
        metadata = data.get("metadata")
        return cls(
            id=str(data["id"]),
            type=data["type"],
            title=str(data.get("title") or ""),
            description=data.get("description"),
            path=str(data.get("path") or ""),
            source_run_id=data.get("source_run_id"),
            source_trace_event_id=data.get("source_trace_event_id"),
            metadata=metadata if isinstance(metadata, dict) else {},
            created_at=str(data["created_at"]),
            updated_at=str(data["updated_at"]),
        )
