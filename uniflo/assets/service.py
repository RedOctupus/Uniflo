"""File-backed user-level long-term asset library."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import re
import shutil
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from filelock import FileLock

from uniflo.assets.models import AssetChangeEvent, AssetRecord
from uniflo.assets.store import AssetStore
from uniflo.assets.types import AssetRecord as IndexedAssetRecord
from uniflo.config.paths import get_assets_library_dir
from uniflo.data.json_store import append_jsonl, read_json, write_json
from uniflo.utils.document import SUPPORTED_EXTENSIONS, extract_text
from uniflo.utils.helpers import detect_image_mime, ensure_dir, safe_filename

DEFAULT_RETENTION_DAYS = 30
DEFAULT_MAX_FILE_SIZE = 20 * 1024 * 1024
DEFAULT_MAX_EXTRACTED_CHARS = 500_000
DEFAULT_PREVIEW_CHARS = 4_000

_README = """# Uniflo Asset Library

This directory stores the user's long-term file library.

- `files/` contains active or archived original-file copies.
- `extracted/` contains extracted text used for indexing and search.
- `trash/` contains soft-deleted files until their purge date.
- `index.json` is managed by Uniflo and should not be edited manually.
- `changelog.jsonl` is append-only mutation history.

Add, update, archive, unarchive, and delete files through the Uniflo API so the
index and changelog stay consistent.
"""


class AssetService:
    """Small service layer for best-effort workspace asset registration."""

    _SUMMARY_TYPES = {"application", "first_level_skill"}
    _MAX_FIELD_CHARS = 240
    _TOKEN_SPLIT_RE = re.compile(r"[\s,.;:!?/\\|()[\]{}<>\"'`~@#$%^&*+=_-]+")

    def __init__(self, store: AssetStore) -> None:
        self.store = store

    def search(
        self,
        query: str,
        type: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Search workspace assets using deterministic keyword matching."""
        normalized_query = self._normalize_text(query)
        tokens = self._tokenize(query)
        if not normalized_query or limit <= 0:
            return []

        results: list[dict[str, Any]] = []
        for record in self._safe_records():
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
        """Return one workspace asset record summary, or None when unavailable."""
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
        """List workspace asset record summaries."""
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
        """Build a compact, best-effort workspace asset directory for agent context."""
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

    def create_application_asset(
        self,
        *,
        name: str,
        path: str,
        source_run_id: str,
        source_trace_event_id: str | None,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> IndexedAssetRecord:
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

    @classmethod
    def _compact(cls, value: Any) -> str:
        text = " ".join(str(value).split())
        if len(text) <= cls._MAX_FIELD_CHARS:
            return text
        return text[: cls._MAX_FIELD_CHARS - 3].rstrip() + "..."

    def _safe_records(self) -> list[IndexedAssetRecord]:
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
    def _record_summary(cls, record: IndexedAssetRecord) -> dict[str, Any]:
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
    def _metadata_text(cls, record: IndexedAssetRecord) -> str:
        values = [
            record.metadata.get("kind"),
            record.metadata.get("level"),
        ]
        return cls._normalize_text(" ".join(str(value) for value in values if value is not None))

    @classmethod
    def _score_record(
        cls,
        record: IndexedAssetRecord,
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


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _new_asset_id() -> str:
    return f"asset_{uuid.uuid4().hex[:12]}"


def _new_event_id() -> str:
    return f"asset_evt_{uuid.uuid4().hex[:12]}"


def _normalize_tags(tags: list[str] | str | None) -> list[str]:
    if tags is None:
        return []
    if isinstance(tags, str):
        raw = tags.replace(";", ",").split(",")
    else:
        raw = [str(item) for item in tags]
    seen: set[str] = set()
    result: list[str] = []
    for item in raw:
        tag = item.strip()
        key = tag.lower()
        if tag and key not in seen:
            seen.add(key)
            result.append(tag)
    return result


class AssetLibraryService:
    """A JSON-indexed, file-backed library shared by all user workspaces."""

    def __init__(
        self,
        root: Path | None = None,
        *,
        retention_days: int = DEFAULT_RETENTION_DAYS,
        max_file_size: int = DEFAULT_MAX_FILE_SIZE,
        max_extracted_chars: int = DEFAULT_MAX_EXTRACTED_CHARS,
        preview_chars: int = DEFAULT_PREVIEW_CHARS,
    ) -> None:
        self.root = ensure_dir(root or get_assets_library_dir()).resolve()
        self.files_dir = ensure_dir(self.root / "files")
        self.extracted_dir = ensure_dir(self.root / "extracted")
        self.trash_dir = ensure_dir(self.root / "trash")
        self.index_path = self.root / "index.json"
        self.changelog_path = self.root / "changelog.jsonl"
        self.lock_path = self.root / ".library.lock"
        self.retention_days = retention_days
        self.max_file_size = max_file_size
        self.max_extracted_chars = max_extracted_chars
        self.preview_chars = preview_chars
        self._ensure_readme()

    def _lock(self) -> FileLock:
        return FileLock(str(self.lock_path))

    def _ensure_readme(self) -> None:
        readme = self.root / "README.md"
        if not readme.exists():
            readme.write_text(_README, encoding="utf-8")

    def _relative(self, path: Path) -> str:
        return path.resolve().relative_to(self.root).as_posix()

    def resolve_library_path(self, relative_path: str | None) -> Path | None:
        if not relative_path:
            return None
        path = (self.root / relative_path).resolve()
        try:
            path.relative_to(self.root)
        except ValueError as exc:
            raise PermissionError(f"Path escapes asset library: {relative_path}") from exc
        return path

    def _read_records_unlocked(self) -> list[AssetRecord]:
        raw = read_json(self.index_path, {"version": 1, "assets": []})
        if isinstance(raw, list):
            items = raw
        elif isinstance(raw, dict) and isinstance(raw.get("assets"), list):
            items = raw["assets"]
        else:
            items = []
        records: list[AssetRecord] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            try:
                records.append(AssetRecord.from_dict(item))
            except (KeyError, TypeError, ValueError):
                continue
        return records

    def _write_records_unlocked(self, records: list[AssetRecord]) -> None:
        write_json(
            self.index_path,
            {
                "version": 1,
                "updated_at": utc_now(),
                "assets": [record.to_dict() for record in records],
            },
        )

    def _append_event_unlocked(
        self,
        asset_id: str,
        event_type: str,
        data: dict[str, Any] | None = None,
    ) -> AssetChangeEvent:
        event = AssetChangeEvent(
            event_id=_new_event_id(),
            asset_id=asset_id,
            type=event_type,  # type: ignore[arg-type]
            timestamp=utc_now(),
            data=data or {},
        )
        append_jsonl(self.changelog_path, event.to_dict())
        return event

    def _find_unlocked(self, records: list[AssetRecord], asset_id: str) -> tuple[int, AssetRecord]:
        for index, record in enumerate(records):
            if record.asset_id == asset_id:
                return index, record
        raise KeyError(asset_id)

    def _validate_file(self, filename: str, data: bytes) -> None:
        if not filename or not filename.strip():
            raise ValueError("filename is required")
        if len(data) > self.max_file_size:
            limit = self.max_file_size // (1024 * 1024)
            raise ValueError(f"File '{filename}' exceeds {limit}MB limit")
        suffix = Path(filename).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported file type: {suffix or '(none)'}")

    def _guess_mime(self, filename: str, data: bytes) -> str:
        return detect_image_mime(data[:16]) or mimetypes.guess_type(filename)[0] or "application/octet-stream"

    def _store_file_unlocked(self, asset_id: str, filename: str, data: bytes) -> Path:
        base = safe_filename(filename) or "upload.bin"
        dest_dir = ensure_dir(self.files_dir / asset_id)
        dest = dest_dir / base
        dest.write_bytes(data)
        return dest

    def _remove_path_unlocked(self, relative_path: str | None) -> None:
        path = self.resolve_library_path(relative_path)
        if path and path.exists():
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
                parent = path.parent
                managed_dirs = {self.files_dir, self.extracted_dir, self.trash_dir}
                if (
                    parent != self.root
                    and parent not in managed_dirs
                    and parent.exists()
                    and not any(parent.iterdir())
                ):
                    parent.rmdir()

    def _extract_unlocked(self, asset_id: str, file_path: Path) -> tuple[str | None, str]:
        extracted = extract_text(file_path)
        if not extracted or extracted.startswith("[error:"):
            self._remove_path_unlocked(f"extracted/{asset_id}.txt")
            return None, ""
        if len(extracted) > self.max_extracted_chars:
            extracted = (
                extracted[: self.max_extracted_chars]
                + f"\n\n(truncated, {len(extracted)} chars total)"
            )
        extracted_path = ensure_dir(self.extracted_dir) / f"{asset_id}.txt"
        extracted_path.write_text(extracted, encoding="utf-8")
        return self._relative(extracted_path), extracted[: self.preview_chars]

    def _payload(self, record: AssetRecord, *, include_absolute_paths: bool = False) -> dict[str, Any]:
        payload = record.to_dict()
        if include_absolute_paths:
            file_path = self.resolve_library_path(record.path)
            extracted_path = self.resolve_library_path(record.extracted_text_path)
            payload["absolute_path"] = str(file_path) if file_path else None
            payload["absolute_extracted_text_path"] = str(extracted_path) if extracted_path else None
        return payload

    def ingest_bytes(
        self,
        *,
        filename: str,
        data: bytes,
        tags: list[str] | str | None = None,
        category: str | None = None,
        source: str | None = None,
        notes: str | None = None,
        display_name: str | None = None,
    ) -> AssetRecord:
        self._validate_file(filename, data)
        with self._lock():
            records = self._read_records_unlocked()
            asset_id = _new_asset_id()
            stored = self._store_file_unlocked(asset_id, filename, data)
            extracted_path, preview = self._extract_unlocked(asset_id, stored)
            now = utc_now()
            record = AssetRecord(
                asset_id=asset_id,
                filename=filename,
                display_name=display_name or filename,
                path=self._relative(stored),
                mime=self._guess_mime(filename, data),
                size=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
                tags=_normalize_tags(tags),
                category=category or None,
                source=source or None,
                notes=notes or None,
                status="active",
                created_at=now,
                updated_at=now,
                extracted_text_path=extracted_path,
                preview=preview,
            )
            records.append(record)
            self._write_records_unlocked(records)
            self._append_event_unlocked(asset_id, "created", {"filename": filename, "size": len(data)})
            return record

    def list_records(
        self,
        *,
        include_archived: bool = False,
        include_deleted: bool = False,
    ) -> list[AssetRecord]:
        with self._lock():
            records = self._read_records_unlocked()
        result = []
        for record in records:
            if record.status == "deleted" and not include_deleted:
                continue
            if record.status == "archived" and not include_archived:
                continue
            result.append(record)
        return sorted(result, key=lambda item: item.updated_at, reverse=True)

    def get(self, asset_id: str) -> AssetRecord:
        with self._lock():
            _, record = self._find_unlocked(self._read_records_unlocked(), asset_id)
            return record

    def get_payload(self, asset_id: str, *, include_absolute_paths: bool = False) -> dict[str, Any]:
        return self._payload(self.get(asset_id), include_absolute_paths=include_absolute_paths)

    def get_content(self, asset_id: str) -> str:
        record = self.get(asset_id)
        if record.status == "deleted":
            raise KeyError(asset_id)
        extracted_path = self.resolve_library_path(record.extracted_text_path)
        if extracted_path and extracted_path.is_file():
            return extracted_path.read_text(encoding="utf-8")
        return record.preview

    def get_download_path(self, asset_id: str) -> Path:
        record = self.get(asset_id)
        if record.status == "deleted":
            raise KeyError(asset_id)
        path = self.resolve_library_path(record.path)
        if not path or not path.is_file():
            raise FileNotFoundError(asset_id)
        return path

    def update_metadata(
        self,
        asset_id: str,
        *,
        tags: list[str] | str | None = None,
        category: str | None = None,
        source: str | None = None,
        notes: str | None = None,
        display_name: str | None = None,
    ) -> AssetRecord:
        with self._lock():
            records = self._read_records_unlocked()
            index, record = self._find_unlocked(records, asset_id)
            if record.status == "deleted":
                raise KeyError(asset_id)
            if tags is not None:
                record.tags = _normalize_tags(tags)
            if category is not None:
                record.category = category or None
            if source is not None:
                record.source = source or None
            if notes is not None:
                record.notes = notes or None
            if display_name is not None:
                record.display_name = display_name or record.filename
            record.updated_at = utc_now()
            records[index] = record
            self._write_records_unlocked(records)
            self._append_event_unlocked(asset_id, "metadata_updated")
            return record

    def replace_file(self, asset_id: str, *, filename: str, data: bytes) -> AssetRecord:
        self._validate_file(filename, data)
        with self._lock():
            records = self._read_records_unlocked()
            index, record = self._find_unlocked(records, asset_id)
            if record.status == "deleted":
                raise KeyError(asset_id)
            old_path = record.path
            old_extracted = record.extracted_text_path
            stored = self._store_file_unlocked(asset_id, filename, data)
            extracted_path, preview = self._extract_unlocked(asset_id, stored)
            if old_path != self._relative(stored):
                self._remove_path_unlocked(old_path)
            if old_extracted and old_extracted != extracted_path:
                self._remove_path_unlocked(old_extracted)
            record.filename = filename
            record.display_name = filename
            record.path = self._relative(stored)
            record.mime = self._guess_mime(filename, data)
            record.size = len(data)
            record.sha256 = hashlib.sha256(data).hexdigest()
            record.extracted_text_path = extracted_path
            record.preview = preview
            record.updated_at = utc_now()
            records[index] = record
            self._write_records_unlocked(records)
            self._append_event_unlocked(asset_id, "file_replaced", {"filename": filename, "size": len(data)})
            return record

    def archive(self, asset_id: str) -> AssetRecord:
        with self._lock():
            records = self._read_records_unlocked()
            index, record = self._find_unlocked(records, asset_id)
            if record.status == "deleted":
                raise KeyError(asset_id)
            if record.status != "archived":
                now = utc_now()
                record.status = "archived"
                record.archived_at = now
                record.updated_at = now
                records[index] = record
                self._write_records_unlocked(records)
                self._append_event_unlocked(asset_id, "archived")
            return record

    def unarchive(self, asset_id: str) -> AssetRecord:
        with self._lock():
            records = self._read_records_unlocked()
            index, record = self._find_unlocked(records, asset_id)
            if record.status == "deleted":
                raise KeyError(asset_id)
            if record.status == "archived":
                record.status = "active"
                record.archived_at = None
                record.updated_at = utc_now()
                records[index] = record
                self._write_records_unlocked(records)
                self._append_event_unlocked(asset_id, "unarchived")
            return record

    def soft_delete(self, asset_id: str) -> AssetRecord:
        with self._lock():
            records = self._read_records_unlocked()
            index, record = self._find_unlocked(records, asset_id)
            if record.status == "deleted":
                return record
            source_path = self.resolve_library_path(record.path)
            if source_path and source_path.exists():
                dest_dir = ensure_dir(self.trash_dir / asset_id)
                dest = dest_dir / source_path.name
                if dest.exists():
                    dest.unlink()
                shutil.move(str(source_path), str(dest))
                record.path = self._relative(dest)
            now_dt = datetime.now(timezone.utc)
            now = now_dt.isoformat().replace("+00:00", "Z")
            purge_after = (now_dt + timedelta(days=self.retention_days)).isoformat().replace("+00:00", "Z")
            record.status = "deleted"
            record.deleted_at = now
            record.purge_after = purge_after
            record.archived_at = None
            record.updated_at = now
            records[index] = record
            self._write_records_unlocked(records)
            self._append_event_unlocked(asset_id, "deleted", {"purge_after": purge_after})
            return record

    def purge_deleted(self, *, now: datetime | None = None) -> list[str]:
        cutoff = now or datetime.now(timezone.utc)
        purged: list[str] = []
        with self._lock():
            records = self._read_records_unlocked()
            kept: list[AssetRecord] = []
            for record in records:
                purge_at = _parse_utc(record.purge_after)
                if record.status == "deleted" and purge_at and purge_at <= cutoff:
                    self._remove_path_unlocked(record.path)
                    self._remove_path_unlocked(record.extracted_text_path)
                    asset_trash = self.trash_dir / record.asset_id
                    if asset_trash.exists():
                        shutil.rmtree(asset_trash)
                    asset_files = self.files_dir / record.asset_id
                    if asset_files.exists():
                        shutil.rmtree(asset_files)
                    purged.append(record.asset_id)
                    self._append_event_unlocked(record.asset_id, "purged")
                    continue
                kept.append(record)
            if purged:
                self._write_records_unlocked(kept)
        return purged

    def reconcile(self) -> dict[str, Any]:
        """Sync index records with on-disk library files.

        - Active/archived records whose source file was removed manually are
          converted to soft-deleted records so index state matches storage.
        - Records missing extracted text are re-extracted when the source file
          still exists.
        - Unindexed files under ``files/`` are reported as orphaned.
        """
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat().replace("+00:00", "Z")
        purge_after = (now_dt + timedelta(days=self.retention_days)).isoformat().replace("+00:00", "Z")
        deleted: list[str] = []
        reindexed: list[str] = []
        indexed_file_paths: set[Path] = set()

        with self._lock():
            records = self._read_records_unlocked()
            changed = False

            for index, record in enumerate(records):
                file_path = self.resolve_library_path(record.path)
                if file_path and file_path.is_file():
                    indexed_file_paths.add(file_path.resolve())
                    if record.status != "deleted":
                        extracted_path = self.resolve_library_path(record.extracted_text_path)
                        if not extracted_path or not extracted_path.is_file():
                            extracted_rel, preview = self._extract_unlocked(record.asset_id, file_path)
                            record.extracted_text_path = extracted_rel
                            record.preview = preview
                            record.updated_at = now
                            records[index] = record
                            reindexed.append(record.asset_id)
                            self._append_event_unlocked(
                                record.asset_id,
                                "reindexed",
                                {"reason": "reconcile_missing_extracted"},
                            )
                            changed = True
                    continue

                if record.status == "deleted":
                    continue

                record.status = "deleted"
                record.deleted_at = now
                record.purge_after = purge_after
                record.archived_at = None
                record.updated_at = now
                records[index] = record
                deleted.append(record.asset_id)
                self._append_event_unlocked(
                    record.asset_id,
                    "deleted",
                    {"purge_after": purge_after, "reason": "reconcile_missing_file"},
                )
                changed = True

            if changed:
                self._write_records_unlocked(records)

        orphaned_files: list[str] = []
        for path in self.files_dir.rglob("*"):
            if path.is_file() and path.resolve() not in indexed_file_paths:
                orphaned_files.append(self._relative(path))

        orphaned_files.sort()
        return {
            "deleted": deleted,
            "reindexed": reindexed,
            "orphaned_files": orphaned_files,
            "total_deleted": len(deleted),
            "total_reindexed": len(reindexed),
            "total_orphaned_files": len(orphaned_files),
        }

    def search(
        self,
        *,
        query: str | None = None,
        tags: list[str] | str | None = None,
        category: str | None = None,
        include_archived: bool = False,
        include_deleted: bool = False,
        limit: int = 20,
        offset: int = 0,
        include_absolute_paths: bool = False,
    ) -> list[dict[str, Any]]:
        wanted_tags = {tag.lower() for tag in _normalize_tags(tags)}
        needle = (query or "").strip().lower()
        results: list[dict[str, Any]] = []
        for record in self.list_records(
            include_archived=include_archived,
            include_deleted=include_deleted,
        ):
            if category and (record.category or "").lower() != category.lower():
                continue
            record_tags = {tag.lower() for tag in record.tags}
            if wanted_tags and not wanted_tags.issubset(record_tags):
                continue
            snippet = ""
            if needle and not self._record_matches(record, needle):
                content = self._safe_extracted_content(record)
                pos = content.lower().find(needle) if content else -1
                if pos < 0:
                    continue
                start = max(0, pos - 120)
                end = min(len(content), pos + len(needle) + 120)
                snippet = content[start:end].replace("\n", " ")
            elif needle:
                snippet = record.preview[:240].replace("\n", " ")
            payload = self._payload(record, include_absolute_paths=include_absolute_paths)
            if snippet:
                payload["snippet"] = snippet
            results.append(payload)
        if offset < 0:
            offset = 0
        if limit <= 0:
            return results[offset:]
        return results[offset : offset + limit]

    def _record_matches(self, record: AssetRecord, needle: str) -> bool:
        fields = [
            record.asset_id,
            record.filename,
            record.display_name,
            record.mime,
            record.category or "",
            record.source or "",
            record.notes or "",
            " ".join(record.tags),
            record.preview,
        ]
        return needle in " ".join(fields).lower()

    def _safe_extracted_content(self, record: AssetRecord) -> str:
        path = self.resolve_library_path(record.extracted_text_path)
        if not path or not path.is_file():
            return ""
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return ""

    def read_changelog(
        self,
        *,
        asset_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        if not self.changelog_path.exists():
            return []
        events: list[dict[str, Any]] = []
        with self.changelog_path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    raw = json.loads(line)
                    event = AssetChangeEvent.from_dict(raw)
                except (KeyError, TypeError, json.JSONDecodeError):
                    continue
                if asset_id and event.asset_id != asset_id:
                    continue
                events.append(event.to_dict())
        events.reverse()
        if offset < 0:
            offset = 0
        if limit <= 0:
            return events[offset:]
        return events[offset : offset + limit]
