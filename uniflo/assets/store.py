"""JSON-file asset store."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from uniflo.assets.types import AssetRecord, AssetType
from uniflo.data.json_store import read_json, write_json


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_asset_id() -> str:
    return f"asset_{uuid.uuid4().hex[:12]}"


class AssetStore:
    """Workspace-scoped JSON asset index."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _read_all(self) -> list[AssetRecord]:
        raw = read_json(self.path, [])
        if not isinstance(raw, list):
            return []
        records: list[AssetRecord] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            try:
                records.append(AssetRecord.from_dict(item))
            except (KeyError, TypeError, ValueError):
                continue
        return records

    def _write_all(self, records: list[AssetRecord]) -> None:
        write_json(self.path, [record.to_dict() for record in records])

    def create(
        self,
        *,
        type: AssetType,
        title: str,
        description: str | None,
        path: str,
        source_run_id: str | None,
        source_trace_event_id: str | None,
        metadata: dict[str, Any] | None = None,
    ) -> AssetRecord:
        now = utc_now()
        record = AssetRecord(
            id=new_asset_id(),
            type=type,
            title=title,
            description=description,
            path=path,
            source_run_id=source_run_id,
            source_trace_event_id=source_trace_event_id,
            metadata=dict(metadata or {}),
            created_at=now,
            updated_at=now,
        )
        records = self._read_all()
        records.append(record)
        self._write_all(records)
        return record

    def get(self, asset_id: str) -> AssetRecord | None:
        for record in self._read_all():
            if record.id == asset_id:
                return record
        return None

    def list(self) -> list[AssetRecord]:
        return sorted(self._read_all(), key=lambda item: item.created_at, reverse=True)

    def find_by_path_and_source_run(
        self,
        *,
        path: str,
        source_run_id: str | None,
    ) -> AssetRecord | None:
        for record in self._read_all():
            if record.path == path and record.source_run_id == source_run_id:
                return record
        return None
