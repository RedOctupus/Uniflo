"""Models for desktop organize plans and snapshots."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

DesktopOperationType = Literal["mkdir", "move", "rename"]
DesktopPlanStatus = Literal["draft", "applied"]


@dataclass(slots=True)
class DesktopEntryRecord:
    """One file-system entry captured from the desktop."""

    path: str
    type: Literal["file", "dir"]
    size: int | None
    mtime: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DesktopEntryRecord":
        entry_type = data.get("type") if data.get("type") in {"file", "dir"} else "file"
        return cls(
            path=str(data.get("path") or ""),
            type=entry_type,
            size=int(data["size"]) if isinstance(data.get("size"), int) else None,
            mtime=int(data.get("mtime") or 0),
        )


@dataclass(slots=True)
class DesktopOperation:
    """One planned desktop organize operation."""

    op: DesktopOperationType
    path: str | None = None
    source: str | None = None
    destination: str | None = None
    reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DesktopOperation":
        op = data.get("op")
        if op not in {"mkdir", "move", "rename"}:
            raise ValueError(f"Unsupported desktop organize op: {op!r}")
        return cls(
            op=op,
            path=data.get("path") if isinstance(data.get("path"), str) else None,
            source=data.get("source") if isinstance(data.get("source"), str) else None,
            destination=(
                data.get("destination") if isinstance(data.get("destination"), str) else None
            ),
            reason=data.get("reason") if isinstance(data.get("reason"), str) else None,
        )


@dataclass(slots=True)
class DesktopOrganizePlan:
    """A model-generated, user-confirmed organize plan."""

    plan_id: str
    created_at: str
    desktop_root: str
    summary: str
    rules: dict[str, bool] = field(default_factory=dict)
    operations: list[DesktopOperation] = field(default_factory=list)
    entry_names: list[str] = field(default_factory=list)
    status: DesktopPlanStatus = "draft"
    snapshot_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["operations"] = [operation.to_dict() for operation in self.operations]
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DesktopOrganizePlan":
        raw_rules = data.get("rules") if isinstance(data.get("rules"), dict) else {}
        return cls(
            plan_id=str(data["plan_id"]),
            created_at=str(data["created_at"]),
            desktop_root=str(data["desktop_root"]),
            summary=str(data.get("summary") or ""),
            rules={str(key): bool(value) for key, value in raw_rules.items()},
            operations=[
                DesktopOperation.from_dict(item)
                for item in (data.get("operations") or [])
                if isinstance(item, dict)
            ],
            entry_names=[
                str(item) for item in (data.get("entry_names") or []) if str(item).strip()
            ],
            status=data.get("status") if data.get("status") in {"draft", "applied"} else "draft",
            snapshot_id=data.get("snapshot_id") if isinstance(data.get("snapshot_id"), str) else None,
        )


@dataclass(slots=True)
class DesktopSnapshotRecord:
    """A reversible snapshot created immediately before desktop organize apply."""

    snapshot_id: str
    plan_id: str
    created_at: str
    desktop_root: str
    summary: str
    operations: list[DesktopOperation] = field(default_factory=list)
    entries: list[DesktopEntryRecord] = field(default_factory=list)
    restored_at: str | None = None

    def to_dict(self, *, include_entries: bool = True) -> dict[str, Any]:
        payload = {
            "snapshot_id": self.snapshot_id,
            "plan_id": self.plan_id,
            "created_at": self.created_at,
            "desktop_root": self.desktop_root,
            "summary": self.summary,
            "operations": [operation.to_dict() for operation in self.operations],
            "restored_at": self.restored_at,
            "entry_count": len(self.entries),
            "operation_count": len(self.operations),
        }
        if include_entries:
            payload["entries"] = [entry.to_dict() for entry in self.entries]
        return payload

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DesktopSnapshotRecord":
        return cls(
            snapshot_id=str(data["snapshot_id"]),
            plan_id=str(data["plan_id"]),
            created_at=str(data["created_at"]),
            desktop_root=str(data["desktop_root"]),
            summary=str(data.get("summary") or ""),
            operations=[
                DesktopOperation.from_dict(item)
                for item in (data.get("operations") or [])
                if isinstance(item, dict)
            ],
            entries=[
                DesktopEntryRecord.from_dict(item)
                for item in (data.get("entries") or [])
                if isinstance(item, dict)
            ],
            restored_at=data.get("restored_at") if isinstance(data.get("restored_at"), str) else None,
        )
