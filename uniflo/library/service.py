"""File-backed user-level long-term library."""

from __future__ import annotations

import hashlib
import json
import mimetypes
import re
import shutil
import uuid
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from filelock import FileLock

from uniflo.library.models import LibraryChangeEvent, LibraryRecord, LibrarySnapshotRecord
from uniflo.config.paths import get_library_dir, get_library_snapshot_dir
from uniflo.data.json_store import append_jsonl, read_json, write_json
from uniflo.utils.document import SUPPORTED_EXTENSIONS, extract_text
from uniflo.utils.helpers import detect_image_mime, ensure_dir, safe_filename

DEFAULT_RETENTION_DAYS = 30
DEFAULT_MAX_FILE_SIZE = 20 * 1024 * 1024
DEFAULT_MAX_EXTRACTED_CHARS = 500_000
DEFAULT_PREVIEW_CHARS = 4_000
DEFAULT_MAX_SNAPSHOTS = 20

_README = """# Uniflo Library

This directory stores the user's long-term file library.

- `files/` contains active or archived original-file copies.
- `extracted/` contains extracted text used for indexing and search.
- `trash/` contains soft-deleted files until their purge date.
- `snapshots/` contains full-library restore points.
- `index.json` is managed by Uniflo and should not be edited manually.
- `changelog.jsonl` is append-only mutation history.

Add, update, archive, unarchive, and delete files through the Uniflo API so the
index and changelog stay consistent.
"""



def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_utc(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _new_file_id() -> str:
    return f"file_{uuid.uuid4().hex[:12]}"


def _new_event_id() -> str:
    return f"library_evt_{uuid.uuid4().hex[:12]}"


def _new_snapshot_id() -> str:
    return f"library_snapshot_{uuid.uuid4().hex[:12]}"


def _library_query_tokens(query: str | None) -> list[str]:
    """Lowercase tokens split on whitespace; empty query → no tokens."""
    q = (query or "").strip().lower()
    if not q:
        return []
    return [t for t in re.split(r"\s+", q) if t]


_FUZZY_WORD_RE = re.compile(r"[\w\-.]{3,}", re.UNICODE)


def _fuzzy_token_in_text(token: str, text_lower: str, *, cutoff: float = 0.78) -> bool:
    """True if *token* is substring of *text_lower* or close to some word (typo-tolerant)."""
    if not token or not text_lower:
        return False
    if token in text_lower:
        return True
    if len(token) < 4:
        return False

    candidates: set[str] = set()
    for w in _FUZZY_WORD_RE.findall(text_lower):
        candidates.add(w)
        for p in re.split(r"_+", w):
            if len(p) >= 3:
                candidates.add(p)
        if "." in w:
            stem = w.rsplit(".", 1)[0]
            for p in re.split(r"_+", stem):
                if len(p) >= 3:
                    candidates.add(p)

    for w in candidates:
        if len(w) < 4:
            continue
        if SequenceMatcher(None, token, w).ratio() >= cutoff:
            return True
    return False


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


class LibraryService:
    """A JSON-indexed, file-backed library shared by all user workspaces."""

    def __init__(
        self,
        root: Path | None = None,
        *,
        retention_days: int = DEFAULT_RETENTION_DAYS,
        max_file_size: int = DEFAULT_MAX_FILE_SIZE,
        max_extracted_chars: int = DEFAULT_MAX_EXTRACTED_CHARS,
        preview_chars: int = DEFAULT_PREVIEW_CHARS,
        max_snapshots: int = DEFAULT_MAX_SNAPSHOTS,
    ) -> None:
        self.root = ensure_dir(root or get_library_dir()).resolve()
        self.files_dir = ensure_dir(self.root / "files")
        self.extracted_dir = ensure_dir(self.root / "extracted")
        self.trash_dir = ensure_dir(self.root / "trash")
        self.snapshots_dir = ensure_dir(
            (root / "snapshots") if root is not None else get_library_snapshot_dir()
        ).resolve()
        self.index_path = self.root / "index.json"
        self.changelog_path = self.root / "changelog.jsonl"
        self.lock_path = self.root / ".library.lock"
        self.retention_days = retention_days
        self.max_file_size = max_file_size
        self.max_extracted_chars = max_extracted_chars
        self.preview_chars = preview_chars
        self.max_snapshots = max_snapshots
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
            raise PermissionError(f"Path escapes library: {relative_path}") from exc
        return path

    def _read_records_unlocked(self) -> list[LibraryRecord]:
        raw = read_json(self.index_path, {"version": 1, "files": []})
        if isinstance(raw, list):
            items = raw
        elif isinstance(raw, dict) and isinstance(raw.get("files"), list):
            items = raw["files"]
        elif isinstance(raw, dict) and isinstance(raw.get("assets"), list):
            items = raw["assets"]
        else:
            items = []
        records: list[LibraryRecord] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            try:
                records.append(LibraryRecord.from_dict(item))
            except (KeyError, TypeError, ValueError):
                continue
        return records

    def _write_records_unlocked(self, records: list[LibraryRecord]) -> None:
        write_json(
            self.index_path,
            {
                "version": 1,
                "updated_at": utc_now(),
                "files": [record.to_dict() for record in records],
            },
        )

    def _append_event_unlocked(
        self,
        file_id: str,
        event_type: str,
        data: dict[str, Any] | None = None,
    ) -> LibraryChangeEvent:
        event = LibraryChangeEvent(
            event_id=_new_event_id(),
            file_id=file_id,
            type=event_type,  # type: ignore[arg-type]
            timestamp=utc_now(),
            data=data or {},
        )
        append_jsonl(self.changelog_path, event.to_dict())
        return event

    def _snapshot_meta_path(self, snapshot_id: str) -> Path:
        return self.snapshots_dir / snapshot_id / "meta.json"

    def _snapshot_dir(self, snapshot_id: str) -> Path:
        return self.snapshots_dir / snapshot_id

    def _snapshot_counts(self, records: list[LibraryRecord]) -> tuple[int, int, int]:
        active = archived = deleted = 0
        for record in records:
            if record.status == "archived":
                archived += 1
            elif record.status == "deleted":
                deleted += 1
            else:
                active += 1
        return active, archived, deleted

    def _read_snapshot_meta(self, snapshot_id: str) -> LibrarySnapshotRecord:
        meta = read_json(self._snapshot_meta_path(snapshot_id), None)
        if not isinstance(meta, dict):
            raise KeyError(snapshot_id)
        return LibrarySnapshotRecord.from_dict(meta)

    def _write_snapshot_meta(self, snapshot: LibrarySnapshotRecord) -> None:
        write_json(self._snapshot_meta_path(snapshot.snapshot_id), snapshot.to_dict())

    def _sorted_snapshot_metas(self) -> list[LibrarySnapshotRecord]:
        snapshots: list[LibrarySnapshotRecord] = []
        for meta_path in self.snapshots_dir.glob("*/meta.json"):
            meta = read_json(meta_path, None)
            if not isinstance(meta, dict):
                continue
            try:
                snapshots.append(LibrarySnapshotRecord.from_dict(meta))
            except (KeyError, TypeError, ValueError):
                continue
        snapshots.sort(key=lambda item: item.created_at, reverse=True)
        return snapshots

    def _trim_snapshots_unlocked(self) -> None:
        if self.max_snapshots <= 0:
            return
        snapshots = self._sorted_snapshot_metas()
        for snapshot in snapshots[self.max_snapshots :]:
            snapshot_dir = self._snapshot_dir(snapshot.snapshot_id)
            if snapshot_dir.exists():
                shutil.rmtree(snapshot_dir)

    def _find_unlocked(self, records: list[LibraryRecord], file_id: str) -> tuple[int, LibraryRecord]:
        for index, record in enumerate(records):
            if record.file_id == file_id:
                return index, record
        raise KeyError(file_id)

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

    def _store_file_unlocked(self, file_id: str, filename: str, data: bytes) -> Path:
        base = safe_filename(filename) or "upload.bin"
        dest_dir = ensure_dir(self.files_dir / file_id)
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

    def _extract_unlocked(self, file_id: str, file_path: Path) -> tuple[str | None, str]:
        extracted = extract_text(file_path)
        if not extracted or extracted.startswith("[error:"):
            self._remove_path_unlocked(f"extracted/{file_id}.txt")
            return None, ""
        if len(extracted) > self.max_extracted_chars:
            extracted = (
                extracted[: self.max_extracted_chars]
                + f"\n\n(truncated, {len(extracted)} chars total)"
            )
        extracted_path = ensure_dir(self.extracted_dir) / f"{file_id}.txt"
        extracted_path.write_text(extracted, encoding="utf-8")
        return self._relative(extracted_path), extracted[: self.preview_chars]

    def _payload(self, record: LibraryRecord, *, include_absolute_paths: bool = False) -> dict[str, Any]:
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
    ) -> LibraryRecord:
        self._validate_file(filename, data)
        with self._lock():
            records = self._read_records_unlocked()
            file_id = _new_file_id()
            stored = self._store_file_unlocked(file_id, filename, data)
            extracted_path, preview = self._extract_unlocked(file_id, stored)
            now = utc_now()
            record = LibraryRecord(
                file_id=file_id,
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
            self._append_event_unlocked(file_id, "created", {"filename": filename, "size": len(data)})
            return record

    def list_records(
        self,
        *,
        include_archived: bool = False,
        include_deleted: bool = False,
    ) -> list[LibraryRecord]:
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

    def get(self, file_id: str) -> LibraryRecord:
        with self._lock():
            _, record = self._find_unlocked(self._read_records_unlocked(), file_id)
            return record

    def get_payload(self, file_id: str, *, include_absolute_paths: bool = False) -> dict[str, Any]:
        return self._payload(self.get(file_id), include_absolute_paths=include_absolute_paths)

    def get_content(self, file_id: str) -> str:
        record = self.get(file_id)
        if record.status == "deleted":
            raise KeyError(file_id)
        extracted_path = self.resolve_library_path(record.extracted_text_path)
        if extracted_path and extracted_path.is_file():
            return extracted_path.read_text(encoding="utf-8")
        return record.preview

    def get_download_path(self, file_id: str) -> Path:
        record = self.get(file_id)
        if record.status == "deleted":
            raise KeyError(file_id)
        path = self.resolve_library_path(record.path)
        if not path or not path.is_file():
            raise FileNotFoundError(file_id)
        return path

    def update_metadata(
        self,
        file_id: str,
        *,
        tags: list[str] | str | None = None,
        category: str | None = None,
        source: str | None = None,
        notes: str | None = None,
        display_name: str | None = None,
    ) -> LibraryRecord:
        with self._lock():
            records = self._read_records_unlocked()
            index, record = self._find_unlocked(records, file_id)
            if record.status == "deleted":
                raise KeyError(file_id)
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
            self._append_event_unlocked(file_id, "metadata_updated")
            return record

    def replace_file(self, file_id: str, *, filename: str, data: bytes) -> LibraryRecord:
        self._validate_file(filename, data)
        with self._lock():
            records = self._read_records_unlocked()
            index, record = self._find_unlocked(records, file_id)
            if record.status == "deleted":
                raise KeyError(file_id)
            old_path = record.path
            old_extracted = record.extracted_text_path
            stored = self._store_file_unlocked(file_id, filename, data)
            extracted_path, preview = self._extract_unlocked(file_id, stored)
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
            self._append_event_unlocked(file_id, "file_replaced", {"filename": filename, "size": len(data)})
            return record

    def archive(self, file_id: str) -> LibraryRecord:
        with self._lock():
            records = self._read_records_unlocked()
            index, record = self._find_unlocked(records, file_id)
            if record.status == "deleted":
                raise KeyError(file_id)
            if record.status != "archived":
                now = utc_now()
                record.status = "archived"
                record.archived_at = now
                record.updated_at = now
                records[index] = record
                self._write_records_unlocked(records)
                self._append_event_unlocked(file_id, "archived")
            return record

    def unarchive(self, file_id: str) -> LibraryRecord:
        with self._lock():
            records = self._read_records_unlocked()
            index, record = self._find_unlocked(records, file_id)
            if record.status == "deleted":
                raise KeyError(file_id)
            if record.status == "archived":
                record.status = "active"
                record.archived_at = None
                record.updated_at = utc_now()
                records[index] = record
                self._write_records_unlocked(records)
                self._append_event_unlocked(file_id, "unarchived")
            return record

    def soft_delete(self, file_id: str) -> LibraryRecord:
        with self._lock():
            records = self._read_records_unlocked()
            index, record = self._find_unlocked(records, file_id)
            if record.status == "deleted":
                return record
            source_path = self.resolve_library_path(record.path)
            if source_path and source_path.exists():
                dest_dir = ensure_dir(self.trash_dir / file_id)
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
            self._append_event_unlocked(file_id, "deleted", {"purge_after": purge_after})
            return record

    def purge_deleted(self, *, now: datetime | None = None) -> list[str]:
        cutoff = now or datetime.now(timezone.utc)
        purged: list[str] = []
        with self._lock():
            records = self._read_records_unlocked()
            kept: list[LibraryRecord] = []
            for record in records:
                purge_at = _parse_utc(record.purge_after)
                if record.status == "deleted" and purge_at and purge_at <= cutoff:
                    self._remove_path_unlocked(record.path)
                    self._remove_path_unlocked(record.extracted_text_path)
                    file_trash = self.trash_dir / record.file_id
                    if file_trash.exists():
                        shutil.rmtree(file_trash)
                    file_dir = self.files_dir / record.file_id
                    if file_dir.exists():
                        shutil.rmtree(file_dir)
                    purged.append(record.file_id)
                    self._append_event_unlocked(record.file_id, "purged")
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
                            extracted_rel, preview = self._extract_unlocked(record.file_id, file_path)
                            record.extracted_text_path = extracted_rel
                            record.preview = preview
                            record.updated_at = now
                            records[index] = record
                            reindexed.append(record.file_id)
                            self._append_event_unlocked(
                                record.file_id,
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
                deleted.append(record.file_id)
                self._append_event_unlocked(
                    record.file_id,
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

    def create_snapshot(self) -> LibrarySnapshotRecord:
        with self._lock():
            records = self._read_records_unlocked()
            snapshot_id = _new_snapshot_id()
            staging_dir = self.snapshots_dir / f".tmp-{snapshot_id}"
            if staging_dir.exists():
                shutil.rmtree(staging_dir)
            staging_dir.mkdir(parents=True, exist_ok=True)

            if self.index_path.exists():
                shutil.copy2(self.index_path, staging_dir / "index.json")
            for name, source in (
                ("files", self.files_dir),
                ("extracted", self.extracted_dir),
                ("trash", self.trash_dir),
            ):
                target = staging_dir / name
                if source.exists():
                    shutil.copytree(source, target, dirs_exist_ok=True)
                else:
                    target.mkdir(parents=True, exist_ok=True)

            active_count, archived_count, deleted_count = self._snapshot_counts(records)
            snapshot = LibrarySnapshotRecord(
                snapshot_id=snapshot_id,
                created_at=utc_now(),
                library_root=str(self.root),
                snapshot_path=self._relative(staging_dir),
                record_count=len(records),
                active_count=active_count,
                archived_count=archived_count,
                deleted_count=deleted_count,
            )
            self._write_snapshot_meta(snapshot)
            final_dir = self._snapshot_dir(snapshot_id)
            if final_dir.exists():
                shutil.rmtree(final_dir)
            staging_dir.replace(final_dir)
            snapshot.snapshot_path = self._relative(final_dir)
            self._write_snapshot_meta(snapshot)
            self._trim_snapshots_unlocked()
            self._append_event_unlocked(
                "__library__",
                "snapshot_created",
                {"snapshot_id": snapshot.snapshot_id, "record_count": snapshot.record_count},
            )
            return snapshot

    def list_snapshots(self, *, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        with self._lock():
            snapshots = [snapshot.to_dict() for snapshot in self._sorted_snapshot_metas()]
        if offset < 0:
            offset = 0
        if limit <= 0:
            return snapshots[offset:]
        return snapshots[offset : offset + limit]

    def get_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        with self._lock():
            snapshot = self._read_snapshot_meta(snapshot_id)
            snapshot_dir = self._snapshot_dir(snapshot_id)
            payload = snapshot.to_dict()
            payload["files"] = {
                "index_path": "index.json",
                "files_dir": "files",
                "extracted_dir": "extracted",
                "trash_dir": "trash",
            }
            payload["exists"] = snapshot_dir.exists()
            return payload

    def delete_snapshot(self, snapshot_id: str) -> LibrarySnapshotRecord:
        with self._lock():
            snapshot = self._read_snapshot_meta(snapshot_id)
            snapshot_dir = self._snapshot_dir(snapshot_id)
            if not snapshot_dir.is_dir():
                raise KeyError(snapshot_id)
            shutil.rmtree(snapshot_dir)
            self._append_event_unlocked(
                "__library__",
                "snapshot_deleted",
                {"snapshot_id": snapshot.snapshot_id},
            )
            return snapshot

    def restore_snapshot(self, snapshot_id: str) -> LibrarySnapshotRecord:
        with self._lock():
            snapshot = self._read_snapshot_meta(snapshot_id)
            snapshot_dir = self._snapshot_dir(snapshot_id)
            if not snapshot_dir.is_dir():
                raise KeyError(snapshot_id)

            backup_dir = self.root / f".restore-backup-{snapshot_id}"
            if backup_dir.exists():
                shutil.rmtree(backup_dir)
            backup_dir.mkdir(parents=True, exist_ok=True)

            managed_items = {
                "index.json": self.index_path,
                "files": self.files_dir,
                "extracted": self.extracted_dir,
                "trash": self.trash_dir,
            }

            try:
                for name, current in managed_items.items():
                    if current.exists():
                        shutil.move(str(current), str(backup_dir / name))
                source_index = snapshot_dir / "index.json"
                if source_index.exists():
                    shutil.copy2(source_index, self.index_path)
                else:
                    write_json(self.index_path, {"version": 1, "updated_at": utc_now(), "files": []})
                for name in ("files", "extracted", "trash"):
                    source_dir = snapshot_dir / name
                    target_dir = self.root / name
                    if source_dir.exists():
                        shutil.copytree(source_dir, target_dir, dirs_exist_ok=True)
                    else:
                        ensure_dir(target_dir)
            except Exception:
                for name, current in managed_items.items():
                    if current.exists():
                        if current.is_dir():
                            shutil.rmtree(current)
                        else:
                            current.unlink()
                    backup_item = backup_dir / name
                    if backup_item.exists():
                        shutil.move(str(backup_item), str(current))
                raise
            finally:
                if backup_dir.exists():
                    shutil.rmtree(backup_dir)

            snapshot.restored_at = utc_now()
            self._write_snapshot_meta(snapshot)
            self._append_event_unlocked(
                "__library__",
                "snapshot_restored",
                {"snapshot_id": snapshot.snapshot_id},
            )
            return snapshot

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
        fuzzy: bool = True,
    ) -> list[dict[str, Any]]:
        wanted_tags = {tag.lower() for tag in _normalize_tags(tags)}
        tokens = _library_query_tokens(query)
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
            if not tokens:
                pass
            elif self._record_matches_tokens(record, tokens, fuzzy=fuzzy):
                snippet = record.preview[:240].replace("\n", " ")
            else:
                content = self._safe_extracted_content(record)
                if not content:
                    continue
                lower = content.lower()
                if not all(t in lower for t in tokens):
                    continue
                pos = min(lower.find(t) for t in tokens)
                span = max(len(t) for t in tokens)
                start = max(0, pos - 120)
                end = min(len(content), pos + span + 120)
                snippet = content[start:end].replace("\n", " ")
            payload = self._payload(record, include_absolute_paths=include_absolute_paths)
            if snippet:
                payload["snippet"] = snippet
            results.append(payload)
        if offset < 0:
            offset = 0
        if limit <= 0:
            return results[offset:]
        return results[offset : offset + limit]

    def _haystack_for_record(self, record: LibraryRecord) -> str:
        fields = [
            record.file_id,
            record.filename,
            record.display_name or "",
            record.mime or "",
            record.category or "",
            record.source or "",
            record.notes or "",
            " ".join(record.tags),
            record.preview or "",
        ]
        return " ".join(str(f) for f in fields).lower()

    def _record_matches_tokens(
        self, record: LibraryRecord, tokens: list[str], *, fuzzy: bool
    ) -> bool:
        if not tokens:
            return True
        hay = self._haystack_for_record(record)
        for t in tokens:
            if t in hay:
                continue
            if fuzzy and _fuzzy_token_in_text(t, hay):
                continue
            return False
        return True

    def _safe_extracted_content(self, record: LibraryRecord) -> str:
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
        file_id: str | None = None,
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
                    event = LibraryChangeEvent.from_dict(raw)
                except (KeyError, TypeError, json.JSONDecodeError):
                    continue
                if file_id and event.file_id != file_id:
                    continue
                events.append(event.to_dict())
        events.reverse()
        if offset < 0:
            offset = 0
        if limit <= 0:
            return events[offset:]
        return events[offset : offset + limit]
