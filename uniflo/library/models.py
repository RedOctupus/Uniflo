"""Models for the user-level long-term library."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

LibraryStatus = Literal["active", "archived", "deleted"]
LibraryChangeType = Literal[
    "created",
    "metadata_updated",
    "file_replaced",
    "archived",
    "unarchived",
    "deleted",
    "purged",
    "reindexed",
    "snapshot_created",
    "snapshot_restored",
    "snapshot_deleted",
]


@dataclass(slots=True)
class LibraryRecord:
    """One file stored in the user's shared long-term library."""

    file_id: str
    filename: str
    display_name: str
    path: str
    mime: str
    size: int
    sha256: str
    created_at: str
    updated_at: str
    tags: list[str] = field(default_factory=list)
    category: str | None = None
    source: str | None = None
    notes: str | None = None
    status: LibraryStatus = "active"
    archived_at: str | None = None
    deleted_at: str | None = None
    purge_after: str | None = None
    extracted_text_path: str | None = None
    preview: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LibraryRecord":
        status = data.get("status") if data.get("status") in {"active", "archived", "deleted"} else "active"
        tags = data.get("tags")
        if not isinstance(tags, list):
            tags = []
        file_id = data.get("file_id") or data.get("asset_id")
        if not file_id:
            raise KeyError("file_id")
        return cls(
            file_id=str(file_id),
            filename=str(data.get("filename") or ""),
            display_name=str(data.get("display_name") or data.get("filename") or ""),
            path=str(data.get("path") or ""),
            mime=str(data.get("mime") or "application/octet-stream"),
            size=int(data.get("size") or 0),
            sha256=str(data.get("sha256") or ""),
            created_at=str(data.get("created_at") or ""),
            updated_at=str(data.get("updated_at") or ""),
            tags=[str(tag) for tag in tags if str(tag).strip()],
            category=data.get("category") if isinstance(data.get("category"), str) else None,
            source=data.get("source") if isinstance(data.get("source"), str) else None,
            notes=data.get("notes") if isinstance(data.get("notes"), str) else None,
            status=status,
            archived_at=data.get("archived_at") if isinstance(data.get("archived_at"), str) else None,
            deleted_at=data.get("deleted_at") if isinstance(data.get("deleted_at"), str) else None,
            purge_after=data.get("purge_after") if isinstance(data.get("purge_after"), str) else None,
            extracted_text_path=(
                data.get("extracted_text_path")
                if isinstance(data.get("extracted_text_path"), str)
                else None
            ),
            preview=str(data.get("preview") or ""),
        )


@dataclass(slots=True)
class LibraryChangeEvent:
    """Append-only audit event for library mutations."""

    event_id: str
    file_id: str
    type: LibraryChangeType
    timestamp: str
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LibraryChangeEvent":
        file_id = data.get("file_id") or data.get("asset_id")
        if not file_id:
            raise KeyError("file_id")
        return cls(
            event_id=str(data["event_id"]),
            file_id=str(file_id),
            type=data["type"],
            timestamp=str(data["timestamp"]),
            data=data.get("data") if isinstance(data.get("data"), dict) else {},
        )


@dataclass(slots=True)
class LibrarySnapshotRecord:
    """One restorable full-library snapshot."""

    snapshot_id: str
    created_at: str
    library_root: str
    snapshot_path: str
    record_count: int
    active_count: int
    archived_count: int
    deleted_count: int
    restored_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "LibrarySnapshotRecord":
        return cls(
            snapshot_id=str(data["snapshot_id"]),
            created_at=str(data["created_at"]),
            library_root=str(data["library_root"]),
            snapshot_path=str(data["snapshot_path"]),
            record_count=int(data.get("record_count") or 0),
            active_count=int(data.get("active_count") or 0),
            archived_count=int(data.get("archived_count") or 0),
            deleted_count=int(data.get("deleted_count") or 0),
            restored_at=data.get("restored_at") if isinstance(data.get("restored_at"), str) else None,
        )
