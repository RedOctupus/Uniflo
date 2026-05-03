"""Asset creation and summary services."""

from __future__ import annotations

import re
from typing import Any

from uniflo.assets.store import AssetStore
from uniflo.assets.types import AssetRecord


class AssetService:
    """Small service layer for best-effort asset registration."""

    _SUMMARY_TYPES = {"application", "first_level_skill"}
    _MAX_FIELD_CHARS = 240
    _TOKEN_SPLIT_RE = re.compile(r"[\s,.;:!?，。；：！？、/\\|()[\]{}<>\"'`~@#$%^&*+=_-]+")

    def __init__(self, store: AssetStore) -> None:
        self.store = store

    def search(
        self,
        query: str,
        type: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Search assets using deterministic keyword matching."""
        normalized_query = self._normalize_text(query)
        tokens = self._tokenize(query)
        if not normalized_query or limit <= 0:
            return []

        records = self._safe_records()
        results: list[dict[str, Any]] = []
        for record in records:
            if type and record.type != type:
                continue
            score = self._score_record(record, normalized_query, tokens)
            if score <= 0:
                continue
            data = self._record_summary(record)
            data["score"] = score
            results.append(data)

        results.sort(
            key=lambda item: (
                -int(item.get("score") or 0),
                str(item.get("title") or ""),
                str(item.get("id") or ""),
            )
        )
        return results[:limit]

    def get(self, asset_id: str) -> dict[str, Any] | None:
        """Return one asset record summary, or None when unavailable."""
        try:
            record = self.store.get(asset_id)
        except Exception:
            return None
        return self._record_summary(record) if record is not None else None

    def list(
        self,
        type: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """List asset record summaries."""
        if limit <= 0:
            return []
        results: list[dict[str, Any]] = []
        for record in self._safe_records():
            if type and record.type != type:
                continue
            results.append(self._record_summary(record))
            if len(results) >= limit:
                break
        return results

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

    def _safe_records(self) -> list[AssetRecord]:
        try:
            return self.store.list()
        except Exception:
            return []

    @classmethod
    def _normalize_text(cls, value: Any) -> str:
        return " ".join(str(value or "").lower().split())

    @classmethod
    def _tokenize(cls, value: Any) -> list[str]:
        normalized = cls._normalize_text(value)
        if not normalized:
            return []
        return [token for token in cls._TOKEN_SPLIT_RE.split(normalized) if token]

    @classmethod
    def _record_summary(cls, record: AssetRecord) -> dict[str, Any]:
        return {
            "id": record.id,
            "type": record.type,
            "title": record.title,
            "description": record.description,
            "path": record.path,
            "metadata": dict(record.metadata),
            "source_run_id": record.source_run_id,
            "source_trace_event_id": record.source_trace_event_id,
            "updated_at": record.updated_at,
        }

    @classmethod
    def _metadata_text(cls, record: AssetRecord) -> str:
        values = [
            record.metadata.get("kind"),
            record.metadata.get("level"),
        ]
        return cls._normalize_text(" ".join(str(value) for value in values if value is not None))

    @classmethod
    def _score_record(
        cls,
        record: AssetRecord,
        query: str,
        tokens: list[str],
    ) -> int:
        title = cls._normalize_text(record.title)
        description = cls._normalize_text(record.description)
        path = cls._normalize_text(record.path)
        metadata = cls._metadata_text(record)

        score = 0
        if query in title:
            score += 12
        if query in description:
            score += 10
        if query in path:
            score += 8

        for token in tokens:
            if token in title:
                score += 6
            if token in description:
                score += 4
            if token in path:
                score += 3
            if token in metadata:
                score += 1
        return score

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

    def create_filesystem_asset(
        self,
        *,
        title: str,
        storage_root: str,
        rel_path: str,
        abs_path: str,
        entry_type: str,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AssetRecord:
        """Register a file-browser resource as a reusable file asset.

        Files and directories both stay within the existing ``file`` asset type;
        callers can distinguish folders via ``metadata.entry_type``.
        """
        normalized_root = str(storage_root or "workspace").strip() or "workspace"
        normalized_rel_path = self._normalize_asset_path(rel_path)
        normalized_entry_type = "directory" if entry_type == "directory" else "file"
        asset_path = self._asset_path(normalized_root, normalized_rel_path)

        for record in self._safe_records():
            if record.type != "file":
                continue
            if record.metadata.get("kind") != "filesystem_context":
                continue
            if record.metadata.get("storage_root") != normalized_root:
                continue
            if self._normalize_asset_path(record.metadata.get("rel_path")) != normalized_rel_path:
                continue
            if record.metadata.get("entry_type") != normalized_entry_type:
                continue
            return record

        merged_metadata = dict(metadata or {})
        merged_metadata.update(
            {
                "kind": "filesystem_context",
                "storage_root": normalized_root,
                "rel_path": normalized_rel_path,
                "abs_path": str(abs_path),
                "entry_type": normalized_entry_type,
            }
        )
        return self.store.create(
            type="file",
            title=title,
            description=description,
            path=asset_path,
            source_run_id=None,
            source_trace_event_id=None,
            metadata=merged_metadata,
        )

    @staticmethod
    def _normalize_asset_path(value: Any) -> str:
        return "/".join(part for part in str(value or "").replace("\\", "/").split("/") if part)

    @staticmethod
    def _asset_path(storage_root: str, rel_path: str) -> str:
        return f"{storage_root}:/{rel_path}" if rel_path else f"{storage_root}:/"
