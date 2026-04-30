"""Asset creation services."""

from __future__ import annotations

from typing import Any

from uniflo.assets.store import AssetStore
from uniflo.assets.types import AssetRecord


class AssetService:
    """Small service layer for best-effort asset registration."""

    def __init__(self, store: AssetStore) -> None:
        self.store = store

    def create_application_asset(
        self,
        *,
        name: str,
        path: str,
        source_run_id: str,
        source_trace_event_id: str | None,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AssetRecord:
        existing = self.store.find_by_path_and_source_run(
            path=path,
            source_run_id=source_run_id,
        )
        if existing is not None:
            return existing

        merged_metadata = dict(metadata or {})
        merged_metadata.setdefault("kind", "workflow_app")
        merged_metadata.setdefault("level", 2)
        return self.store.create(
            type="application",
            title=name,
            description=description,
            path=path,
            source_run_id=source_run_id,
            source_trace_event_id=source_trace_event_id,
            metadata=merged_metadata,
        )
