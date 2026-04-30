"""Asset creation and summary services."""

from __future__ import annotations

from typing import Any

from uniflo.assets.store import AssetStore
from uniflo.assets.types import AssetRecord


class AssetService:
    """Small service layer for best-effort asset registration."""

    _SUMMARY_TYPES = {"application", "first_level_skill"}
    _MAX_FIELD_CHARS = 240

    def __init__(self, store: AssetStore) -> None:
        self.store = store

    def build_summary(self, limit: int = 10) -> str:
        """Build a compact, best-effort asset directory for agent context."""
        if limit <= 0:
            return ""

        try:
            records = self.store.list()
        except Exception:
            return ""

        lines: list[str] = []
        for record in records:
            if record.type not in self._SUMMARY_TYPES:
                continue
            fields = [
                f"type={self._compact(record.type)}",
                f"title={self._compact(record.title)}",
            ]
            if record.description:
                fields.append(f"description={self._compact(record.description)}")
            if record.path:
                fields.append(f"path={self._compact(record.path)}")
            kind = record.metadata.get("kind")
            if kind:
                fields.append(f"kind={self._compact(kind)}")
            if record.updated_at:
                fields.append(f"updated_at={self._compact(record.updated_at)}")
            lines.append("- " + "; ".join(fields))
            if len(lines) >= limit:
                break

        return "\n".join(lines)

    @classmethod
    def _compact(cls, value: Any) -> str:
        text = " ".join(str(value).split())
        if len(text) <= cls._MAX_FIELD_CHARS:
            return text
        return text[: cls._MAX_FIELD_CHARS - 3].rstrip() + "..."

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
