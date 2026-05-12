"""Desktop organize planning, snapshotting, apply, and restore."""

from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable

from filelock import FileLock

from uniflo.config.paths import get_desktop_dir, get_desktop_organize_dir
from uniflo.data.json_store import append_jsonl, read_json, write_json
from uniflo.desktop_organize.models import (
    DesktopEntryRecord,
    DesktopOperation,
    DesktopOrganizePlan,
    DesktopSnapshotRecord,
)
from uniflo.providers.base import LLMProvider
from uniflo.utils.helpers import ensure_dir

DEFAULT_MAX_SNAPSHOTS = 20
DEFAULT_MAX_PLANS = 20
DEFAULT_MAX_TOP_LEVEL_ENTRIES = 120

_DOCUMENT_EXTENSIONS = {
    ".csv",
    ".doc",
    ".docx",
    ".json",
    ".md",
    ".pdf",
    ".ppt",
    ".pptx",
    ".rtf",
    ".txt",
    ".xls",
    ".xlsx",
}
_IMAGE_EXTENSIONS = {".bmp", ".gif", ".jpeg", ".jpg", ".png", ".svg", ".webp"}
_MEDIA_EXTENSIONS = {".avi", ".m4a", ".mkv", ".mov", ".mp3", ".mp4", ".wav", ".wmv"}
_ARCHIVE_EXTENSIONS = {".7z", ".gz", ".rar", ".tar", ".zip"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _new_plan_id() -> str:
    return f"desktop_plan_{uuid.uuid4().hex[:12]}"


def _new_snapshot_id() -> str:
    return f"desktop_snapshot_{uuid.uuid4().hex[:12]}"


def _safe_rel_path(value: str) -> str:
    rel = value.replace("\\", "/").strip().strip("/")
    if not rel:
        raise ValueError("Desktop path must not be empty")
    p = Path(rel)
    if p.is_absolute() or any(part in {"..", ""} for part in p.parts):
        raise ValueError(f"Desktop path is outside desktop root: {value}")
    return p.as_posix()


def _resolve_under(root: Path, relative_path: str) -> Path:
    resolved = (root / _safe_rel_path(relative_path)).resolve()
    resolved.relative_to(root.resolve())
    return resolved


def _json_only(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end >= start:
        return text[start : end + 1]
    return text


def _fallback_folder_for_entry(name: str) -> str:
    suffix = Path(name).suffix.lower()
    if suffix in _DOCUMENT_EXTENSIONS:
        return "Documents"
    if suffix in _IMAGE_EXTENSIONS:
        return "Images"
    if suffix in _MEDIA_EXTENSIONS:
        return "Media"
    if suffix in _ARCHIVE_EXTENSIONS:
        return "Archives"
    return "Other Files"


@dataclass(slots=True)
class DesktopPlanInput:
    desktop_root: str
    rules: dict[str, bool]
    top_level_entries: list[dict[str, Any]]
    truncated: bool


class DesktopOrganizeService:
    """Stateful organizer for the user's system desktop."""

    def __init__(
        self,
        *,
        desktop_root: Path | None = None,
        state_root: Path | None = None,
        provider_getter: Callable[[], LLMProvider | None] | None = None,
        model_getter: Callable[[], str | None] | None = None,
        max_snapshots: int = DEFAULT_MAX_SNAPSHOTS,
        max_plans: int = DEFAULT_MAX_PLANS,
        max_top_level_entries: int = DEFAULT_MAX_TOP_LEVEL_ENTRIES,
    ) -> None:
        self.desktop_root = desktop_root.resolve() if desktop_root is not None else None
        self.state_root = ensure_dir(state_root or get_desktop_organize_dir()).resolve()
        self.plans_dir = ensure_dir(self.state_root / "plans")
        self.snapshots_dir = ensure_dir(self.state_root / "snapshots")
        self.history_path = self.state_root / "history.jsonl"
        self.lock_path = self.state_root / ".desktop-organize.lock"
        self.provider_getter = provider_getter or (lambda: None)
        self.model_getter = model_getter or (lambda: None)
        self.max_snapshots = max_snapshots
        self.max_plans = max_plans
        self.max_top_level_entries = max_top_level_entries

    def _lock(self) -> FileLock:
        return FileLock(str(self.lock_path))

    def get_desktop_root(self) -> Path | None:
        if self.desktop_root is not None:
            return self.desktop_root
        return get_desktop_dir()

    def status(self) -> dict[str, Any]:
        desktop_root = self.get_desktop_root()
        if desktop_root is None or not desktop_root.is_dir():
            return {
                "available": False,
                "desktop_root": None,
                "reason": "Desktop directory is unavailable on this machine",
                "top_level_count": 0,
                "last_snapshot": None,
            }
        top_level_entries, truncated = self._collect_top_level_entries(desktop_root)
        snapshots = self.list_snapshots(limit=1)
        return {
            "available": True,
            "desktop_root": str(desktop_root),
            "top_level_count": len(top_level_entries),
            "top_level_truncated": truncated,
            "last_snapshot": snapshots[0] if snapshots else None,
        }

    def _plan_path(self, plan_id: str) -> Path:
        return self.plans_dir / f"{plan_id}.json"

    def _snapshot_path(self, snapshot_id: str) -> Path:
        return self.snapshots_dir / f"{snapshot_id}.json"

    def _read_plan(self, plan_id: str) -> DesktopOrganizePlan:
        raw = read_json(self._plan_path(plan_id), None)
        if not isinstance(raw, dict):
            raise KeyError(plan_id)
        return DesktopOrganizePlan.from_dict(raw)

    def _write_plan(self, plan: DesktopOrganizePlan) -> None:
        write_json(self._plan_path(plan.plan_id), plan.to_dict())

    def _read_snapshot(self, snapshot_id: str) -> DesktopSnapshotRecord:
        raw = read_json(self._snapshot_path(snapshot_id), None)
        if not isinstance(raw, dict):
            raise KeyError(snapshot_id)
        return DesktopSnapshotRecord.from_dict(raw)

    def _write_snapshot(self, snapshot: DesktopSnapshotRecord) -> None:
        write_json(self._snapshot_path(snapshot.snapshot_id), snapshot.to_dict(include_entries=True))

    def _trim_files(self, pattern: str, *, max_keep: int) -> None:
        if max_keep <= 0:
            return
        paths = sorted(self.state_root.glob(pattern), key=lambda item: item.stat().st_mtime, reverse=True)
        for path in paths[max_keep:]:
            path.unlink(missing_ok=True)

    def _append_history(self, event_type: str, payload: dict[str, Any]) -> None:
        append_jsonl(
            self.history_path,
            {
                "event_id": f"desktop_evt_{uuid.uuid4().hex[:12]}",
                "type": event_type,
                "timestamp": utc_now(),
                "data": payload,
            },
        )

    def _collect_top_level_entries(self, desktop_root: Path) -> tuple[list[dict[str, Any]], bool]:
        entries: list[dict[str, Any]] = []
        truncated = False
        for child in sorted(desktop_root.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower())):
            if child.name.startswith(".") or child.name.lower() in {"desktop.ini", "thumbs.db"}:
                continue
            if len(entries) >= self.max_top_level_entries:
                truncated = True
                break
            try:
                stat = child.stat()
                entries.append(
                    {
                        "name": child.name,
                        "type": "dir" if child.is_dir() else "file",
                        "size": None if child.is_dir() else stat.st_size,
                        "mtime": int(stat.st_mtime),
                    }
                )
            except OSError:
                continue
        return entries, truncated

    def _collect_recursive_entries(self, desktop_root: Path) -> list[DesktopEntryRecord]:
        entries: list[DesktopEntryRecord] = []
        for path in sorted(desktop_root.rglob("*"), key=lambda item: item.as_posix().lower()):
            if path.name.startswith("."):
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            try:
                rel = path.resolve().relative_to(desktop_root.resolve()).as_posix()
            except ValueError:
                continue
            entries.append(
                DesktopEntryRecord(
                    path=rel,
                    type="dir" if path.is_dir() else "file",
                    size=None if path.is_dir() else stat.st_size,
                    mtime=int(stat.st_mtime),
                )
            )
        return entries

    def _normalize_plan_operations(
        self,
        desktop_root: Path,
        operations: list[DesktopOperation],
    ) -> list[DesktopOperation]:
        normalized: list[DesktopOperation] = []
        seen_destinations: set[str] = set()
        top_level_names = {
            item["name"]
            for item in self._collect_top_level_entries(desktop_root)[0]
            if isinstance(item.get("name"), str)
        }
        for operation in operations:
            if operation.op == "mkdir":
                if not operation.path:
                    raise ValueError("mkdir operation requires path")
                path = _safe_rel_path(operation.path)
                _resolve_under(desktop_root, path)
                normalized.append(
                    DesktopOperation(op="mkdir", path=path, reason=operation.reason)
                )
                continue

            if not operation.source or not operation.destination:
                raise ValueError(f"{operation.op} operation requires source and destination")
            source = _safe_rel_path(operation.source)
            destination = _safe_rel_path(operation.destination)
            _resolve_under(desktop_root, source)
            _resolve_under(desktop_root, destination)
            if Path(source).parts[0] not in top_level_names:
                raise ValueError(f"Source must start from a current top-level desktop item: {source}")
            if destination in seen_destinations:
                raise ValueError(f"Duplicate destination in desktop plan: {destination}")
            seen_destinations.add(destination)
            if operation.op == "rename":
                if Path(source).parent.as_posix() != Path(destination).parent.as_posix():
                    raise ValueError("rename must stay within the same parent directory")
            normalized.append(
                DesktopOperation(
                    op=operation.op,
                    source=source,
                    destination=destination,
                    reason=operation.reason,
                )
            )
        return normalized

    async def build_plan(
        self,
        rules: dict[str, bool] | None = None,
        *,
        on_llm_delta: Callable[[str], Awaitable[None]] | None = None,
        on_llm_thinking: Callable[[str], Awaitable[None]] | None = None,
        on_progress: Callable[[str], Awaitable[None]] | None = None,
    ) -> DesktopOrganizePlan:
        desktop_root = self.get_desktop_root()
        if desktop_root is None or not desktop_root.is_dir():
            raise ValueError("Desktop directory is unavailable on this machine")
        top_level_entries, truncated = self._collect_top_level_entries(desktop_root)
        provider = self.provider_getter()
        if provider is None:
            raise RuntimeError("No LLM provider available for desktop organize planning")
        model = self.model_getter() or provider.get_default_model()
        plan_input = DesktopPlanInput(
            desktop_root=str(desktop_root),
            rules={str(key): bool(value) for key, value in (rules or {}).items()},
            top_level_entries=top_level_entries,
            truncated=truncated,
        )
        prompt = self._build_plan_prompt(plan_input)
        if on_progress:
            n = len(top_level_entries)
            suffix = "（桌面列表已截断，仅部分进入模型）" if truncated else ""
            await on_progress(f"已扫描桌面顶层 {n} 项{suffix}。")
        messages = [
            {
                "role": "system",
                "content": (
                    "You plan desktop organization. "
                    "Output JSON only. Do not add markdown fences or commentary."
                ),
            },
            {"role": "user", "content": prompt},
        ]
        if on_progress:
            await on_progress("正在调用模型生成 JSON 计划（可能需要数十秒）…")
        use_stream = on_llm_delta is not None or on_llm_thinking is not None
        if use_stream:
            response = await provider.chat_stream_with_retry(
                messages=messages,
                tools=None,
                model=model,
                temperature=0.2,
                max_tokens=2500,
                on_content_delta=on_llm_delta,
                on_reasoning_delta=on_llm_thinking,
            )
        else:
            response = await provider.chat_with_retry(
                messages=messages,
                tools=None,
                model=model,
                temperature=0.2,
                max_tokens=2500,
            )
        if on_progress:
            await on_progress("模型输出已收齐，正在解析与校验…")
        raw = response.content or ""
        try:
            payload = json.loads(_json_only(raw))
        except json.JSONDecodeError:
            payload = self._fallback_plan_payload(desktop_root, plan_input)
        if not isinstance(payload, dict):
            raise ValueError("Desktop organize planner returned invalid JSON")
        summary = str(payload.get("summary") or "").strip()
        raw_operations = payload.get("operations")
        if not summary:
            raise ValueError("Desktop organize planner returned an empty summary")
        if not isinstance(raw_operations, list):
            raise ValueError("Desktop organize planner must return an operations list")
        operations = [
            DesktopOperation.from_dict(item)
            for item in raw_operations
            if isinstance(item, dict)
        ]
        normalized = self._normalize_plan_operations(desktop_root, operations)
        plan = DesktopOrganizePlan(
            plan_id=_new_plan_id(),
            created_at=utc_now(),
            desktop_root=str(desktop_root),
            summary=summary,
            rules=plan_input.rules,
            operations=normalized,
            entry_names=[item["name"] for item in top_level_entries if isinstance(item.get("name"), str)],
        )
        with self._lock():
            self._write_plan(plan)
            self._trim_files("plans/*.json", max_keep=self.max_plans)
            self._append_history(
                "plan_created",
                {
                    "plan_id": plan.plan_id,
                    "operation_count": len(plan.operations),
                    "truncated": truncated,
                },
            )
        return plan

    def _fallback_plan_payload(
        self,
        desktop_root: Path,
        plan_input: DesktopPlanInput,
    ) -> dict[str, Any]:
        operations: list[dict[str, str]] = []
        folders: set[str] = set()
        for entry in plan_input.top_level_entries:
            if entry.get("type") != "file":
                continue
            name = entry.get("name")
            if not isinstance(name, str) or not name.strip():
                continue
            folder = _fallback_folder_for_entry(name)
            destination = f"{folder}/{name}"
            if (desktop_root / destination).exists():
                continue
            if folder not in folders:
                operations.append(
                    {
                        "op": "mkdir",
                        "path": folder,
                        "reason": "Fallback folder for desktop files",
                    }
                )
                folders.add(folder)
            operations.append(
                {
                    "op": "move",
                    "source": name,
                    "destination": destination,
                    "reason": "Fallback move after planner returned invalid JSON",
                }
            )
        return {
            "summary": (
                "LLM planner returned invalid JSON, so Uniflo generated a conservative "
                "local desktop organize plan."
            ),
            "operations": operations,
        }

    def _build_plan_prompt(self, plan_input: DesktopPlanInput) -> str:
        rules = {
            "byTopic": bool(plan_input.rules.get("byTopic")),
            "byTime": bool(plan_input.rules.get("byTime")),
            "autoTag": bool(plan_input.rules.get("autoTag")),
        }
        payload = {
            "desktop_root": plan_input.desktop_root,
            "rules": rules,
            "top_level_entries": plan_input.top_level_entries,
            "truncated": plan_input.truncated,
            "schema": {
                "summary": "string",
                "operations": [
                    {
                        "op": "mkdir | move | rename",
                        "path": "required for mkdir",
                        "source": "required for move/rename",
                        "destination": "required for move/rename",
                        "reason": "short chinese reason",
                    }
                ],
            },
            "constraints": [
                "Only plan changes inside the desktop root.",
                "Do not delete files.",
                "Do not rewrite file content.",
                "Prefer moving top-level clutter into a few clear folders.",
                "Return valid JSON only.",
            ],
        }
        return json.dumps(payload, ensure_ascii=False, indent=2)

    def list_snapshots(self, *, limit: int = 20, offset: int = 0) -> list[dict[str, Any]]:
        with self._lock():
            snapshots = []
            for path in sorted(
                self.snapshots_dir.glob("*.json"),
                key=lambda item: item.stat().st_mtime,
                reverse=True,
            ):
                raw = read_json(path, None)
                if not isinstance(raw, dict):
                    continue
                try:
                    snapshot = DesktopSnapshotRecord.from_dict(raw)
                except (KeyError, TypeError, ValueError):
                    continue
                snapshots.append(snapshot.to_dict(include_entries=False))
        if offset < 0:
            offset = 0
        if limit <= 0:
            return snapshots[offset:]
        return snapshots[offset : offset + limit]

    def get_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        with self._lock():
            return self._read_snapshot(snapshot_id).to_dict(include_entries=True)

    def apply_plan(self, plan_id: str) -> dict[str, Any]:
        desktop_root = self.get_desktop_root()
        if desktop_root is None or not desktop_root.is_dir():
            raise ValueError("Desktop directory is unavailable on this machine")

        with self._lock():
            plan = self._read_plan(plan_id)
            if plan.status == "applied":
                snapshot = None
                if plan.snapshot_id:
                    try:
                        snapshot = self._read_snapshot(plan.snapshot_id)
                    except KeyError:
                        snapshot = None
                return {
                    "plan": plan.to_dict(),
                    "snapshot": snapshot.to_dict(include_entries=False) if snapshot else None,
                    "already_applied": True,
                }

            snapshot = DesktopSnapshotRecord(
                snapshot_id=_new_snapshot_id(),
                plan_id=plan.plan_id,
                created_at=utc_now(),
                desktop_root=str(desktop_root),
                summary=plan.summary,
                operations=plan.operations,
                entries=self._collect_recursive_entries(desktop_root),
            )
            self._write_snapshot(snapshot)

            applied_ops: list[DesktopOperation] = []
            try:
                for operation in plan.operations:
                    self._apply_operation(desktop_root, operation)
                    applied_ops.append(operation)
            except Exception:
                self._rollback_applied_operations(desktop_root, applied_ops)
                raise

            plan.status = "applied"
            plan.snapshot_id = snapshot.snapshot_id
            self._write_plan(plan)
            self._trim_files("snapshots/*.json", max_keep=self.max_snapshots)
            self._append_history(
                "plan_applied",
                {
                    "plan_id": plan.plan_id,
                    "snapshot_id": snapshot.snapshot_id,
                    "operation_count": len(plan.operations),
                },
            )
            return {
                "plan": plan.to_dict(),
                "snapshot": snapshot.to_dict(include_entries=False),
                "already_applied": False,
            }

    def restore_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        desktop_root = self.get_desktop_root()
        if desktop_root is None or not desktop_root.is_dir():
            raise ValueError("Desktop directory is unavailable on this machine")

        with self._lock():
            snapshot = self._read_snapshot(snapshot_id)
            conflicts = self._detect_restore_conflicts(desktop_root, snapshot.operations)
            if conflicts:
                raise RestoreConflictError(conflicts)
            self._rollback_applied_operations(desktop_root, snapshot.operations)
            snapshot.restored_at = utc_now()
            self._write_snapshot(snapshot)
            plan = self._read_plan(snapshot.plan_id)
            plan.status = "draft"
            plan.snapshot_id = snapshot.snapshot_id
            self._write_plan(plan)
            self._append_history(
                "snapshot_restored",
                {"snapshot_id": snapshot.snapshot_id, "plan_id": snapshot.plan_id},
            )
            return {
                "snapshot": snapshot.to_dict(include_entries=False),
                "plan": plan.to_dict(),
            }

    def delete_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        with self._lock():
            snapshot = self._read_snapshot(snapshot_id)
            snapshot_path = self._snapshot_path(snapshot_id)
            if not snapshot_path.is_file():
                raise KeyError(snapshot_id)
            plan_payload: dict[str, Any] | None = None
            try:
                plan = self._read_plan(snapshot.plan_id)
            except KeyError:
                plan = None
            snapshot_path.unlink()
            if plan is not None and plan.snapshot_id == snapshot_id:
                plan.snapshot_id = None
                self._write_plan(plan)
                plan_payload = plan.to_dict()
            elif plan is not None:
                plan_payload = plan.to_dict()
            self._append_history(
                "snapshot_deleted",
                {
                    "snapshot_id": snapshot.snapshot_id,
                    "plan_id": snapshot.plan_id,
                },
            )
            return {
                "snapshot": snapshot.to_dict(include_entries=False),
                "plan": plan_payload,
            }

    def _apply_operation(self, desktop_root: Path, operation: DesktopOperation) -> None:
        if operation.op == "mkdir":
            assert operation.path is not None
            _resolve_under(desktop_root, operation.path).mkdir(parents=True, exist_ok=True)
            return

        assert operation.source is not None
        assert operation.destination is not None
        source = _resolve_under(desktop_root, operation.source)
        destination = _resolve_under(desktop_root, operation.destination)
        if not source.exists():
            raise FileNotFoundError(f"Desktop source not found: {operation.source}")
        if destination.exists():
            raise FileExistsError(f"Desktop destination already exists: {operation.destination}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(destination))

    def _rollback_applied_operations(
        self,
        desktop_root: Path,
        operations: list[DesktopOperation],
    ) -> None:
        for operation in reversed(operations):
            if operation.op == "mkdir":
                assert operation.path is not None
                target = _resolve_under(desktop_root, operation.path)
                if target.exists() and target.is_dir() and not any(target.iterdir()):
                    target.rmdir()
                continue

            assert operation.source is not None
            assert operation.destination is not None
            source = _resolve_under(desktop_root, operation.source)
            destination = _resolve_under(desktop_root, operation.destination)
            if destination.exists() and not source.exists():
                source.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(destination), str(source))

    def _detect_restore_conflicts(
        self,
        desktop_root: Path,
        operations: list[DesktopOperation],
    ) -> list[dict[str, Any]]:
        conflicts: list[dict[str, Any]] = []
        for operation in reversed(operations):
            if operation.op == "mkdir":
                continue

            assert operation.source is not None
            assert operation.destination is not None
            source = _resolve_under(desktop_root, operation.source)
            destination = _resolve_under(desktop_root, operation.destination)
            if source.exists():
                conflicts.append({"type": "source_already_exists", "path": operation.source})
            if not destination.exists():
                conflicts.append({"type": "destination_missing", "path": operation.destination})
        return conflicts


class RestoreConflictError(RuntimeError):
    """Raised when desktop rollback would overwrite or lose later user edits."""

    def __init__(self, conflicts: list[dict[str, Any]]) -> None:
        super().__init__("Desktop snapshot restore has conflicts")
        self.conflicts = conflicts
