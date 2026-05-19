"""User-mediated access grants for local filesystem operations."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from uniflo.config.paths import get_runtime_subdir
from uniflo.utils.helpers import ensure_dir


_DECISION_TIMEOUT_S = 300
_GRANT_TTL_S = 600


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _resolve(path: str | Path) -> Path:
    return Path(path).expanduser().resolve(strict=False)


def _hash_ops(operations: list[dict[str, Any]]) -> str:
    raw = json.dumps(operations, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


@dataclass(slots=True)
class ToolAccessRequest:
    request_id: str
    session_key: str | None
    tool_name: str
    operation: str
    paths: list[str]
    reason: str
    matched_rule: str
    risk_level: str = "medium"
    context: dict[str, Any] = field(default_factory=dict)
    requested_at: str = field(default_factory=utc_now)
    expires_at: str | None = None
    status: str = "pending"
    plan_hash: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "request_id": self.request_id,
            "session_key": self.session_key,
            "tool_name": self.tool_name,
            "operation": self.operation,
            "paths": list(self.paths),
            "reason": self.reason,
            "matched_rule": self.matched_rule,
            "risk_level": self.risk_level,
            "context": dict(self.context),
            "requested_at": self.requested_at,
            "expires_at": self.expires_at,
            "status": self.status,
            "plan_hash": self.plan_hash,
        }


@dataclass(slots=True)
class ToolAccessGrant:
    grant_id: str
    request_id: str
    session_key: str | None
    tool_name: str
    operation: str
    paths: list[str]
    context: dict[str, Any]
    approved: bool
    approved_by: str | None = None
    approved_at: str = field(default_factory=utc_now)
    expires_at: str | None = None
    single_use: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "grant_id": self.grant_id,
            "request_id": self.request_id,
            "session_key": self.session_key,
            "tool_name": self.tool_name,
            "operation": self.operation,
            "paths": list(self.paths),
            "context": dict(self.context),
            "approved": self.approved,
            "approved_by": self.approved_by,
            "approved_at": self.approved_at,
            "expires_at": self.expires_at,
            "single_use": self.single_use,
        }


@dataclass(slots=True)
class SessionToolAccessGrant:
    grant_id: str
    kind: str
    session_key: str | None
    roots: list[str]
    operations: list[str]
    risk_level: str = "medium"
    created_by: str | None = None
    created_at: str = field(default_factory=utc_now)
    expires_at: str | None = None
    last_used_at: str | None = None
    status: str = "active"

    def to_dict(self) -> dict[str, Any]:
        return {
            "grant_id": self.grant_id,
            "kind": self.kind,
            "session_key": self.session_key,
            "roots": list(self.roots),
            "operations": list(self.operations),
            "risk_level": self.risk_level,
            "created_by": self.created_by,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "last_used_at": self.last_used_at,
            "status": self.status,
        }


@dataclass(slots=True)
class FileBlockedEvent:
    event_id: str
    session_key: str | None
    tool_name: str
    operation: str
    path: str
    reason: str = "file_locked"
    message: str = "文件正在被其他程序占用，Uniflo 暂时不能写入。请关闭 Word/WPS/预览窗口后重试。"
    retryable: bool = True
    context: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utc_now)

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "session_key": self.session_key,
            "tool_name": self.tool_name,
            "operation": self.operation,
            "path": self.path,
            "reason": self.reason,
            "message": self.message,
            "retryable": self.retryable,
            "context": dict(self.context),
            "created_at": self.created_at,
        }


class AccessRequestInterrupt(BaseException):
    """Signal that a tool needs a user-mediated access decision."""

    def __init__(self, request: ToolAccessRequest) -> None:
        self.request = request
        super().__init__(request.reason)


class FileBlockedInterrupt(BaseException):
    """Signal that a local file is locked by another process and user action is needed."""

    def __init__(self, event: FileBlockedEvent) -> None:
        self.event = event
        super().__init__(event.message)

    @property
    def user_message(self) -> str:
        return (
            f"文件正在被其他程序占用，Uniflo 暂时不能写入：{self.event.path}\n"
            "请关闭 Word/WPS/预览窗口或其他正在使用该文件的程序后重试。"
        )


class ToolAccessDenied(RuntimeError):
    pass


class LocalSnapshotConflictError(RuntimeError):
    def __init__(self, conflicts: list[dict[str, Any]]) -> None:
        self.conflicts = conflicts
        super().__init__("Local file snapshot restore has conflicts")


def grant_allows(
    grant: dict[str, Any] | ToolAccessGrant | None,
    *,
    tool_name: str,
    operation: str,
    path: Path,
    context: dict[str, Any] | None = None,
) -> bool:
    if grant is None:
        return False
    data = grant.to_dict() if isinstance(grant, ToolAccessGrant) else grant
    if not data.get("approved"):
        return False
    if data.get("tool_name") != tool_name:
        return False
    grant_op = str(data.get("operation") or "")
    allowed_ops = {grant_op}
    if grant_op == "copy":
        allowed_ops.update({"read", "copy"})
    if grant_op == "move":
        allowed_ops.update({"move"})
    if grant_op == "delete":
        allowed_ops.update({"delete"})
    if grant_op == "mkdir":
        allowed_ops.update({"mkdir"})
    if grant_op == "exec":
        allowed_ops.update({"exec"})
    if grant_op in {"replace", "append", "save_as"}:
        allowed_ops.update({"write", "edit", grant_op})
    if operation not in allowed_ops:
        return False
    resolved = str(path.expanduser().resolve(strict=False))
    if resolved not in {str(_resolve(p)) for p in data.get("paths") or []}:
        return False
    if operation == "exec" or grant_op == "exec":
        ctx = dict(data.get("context") or {})
        provided = dict(context or {})
        return (
            str(ctx.get("command") or "") == str(provided.get("command") or "")
            and str(_resolve(ctx.get("working_dir") or path)) == str(_resolve(provided.get("working_dir") or path))
        )
    return True


_SESSION_GRANT_KINDS = {"local_file_tools", "local_exec"}
_LOCAL_FILE_TOOL_NAMES = {"file_manage", "local_document_apply"}
_LOCAL_FILE_DEFAULT_OPS = {
    "read",
    "write",
    "edit",
    "mkdir",
    "copy",
    "move",
    "rename",
    "delete",
    "replace",
    "append",
    "save_as",
}
_LOCAL_EXEC_DEFAULT_OPS = {"exec", "write", "copy", "move", "delete", "mkdir"}


def _is_under(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def _normalize_session_grant_ops(kind: str, operations: list[str] | tuple[str, ...] | None) -> list[str]:
    defaults = _LOCAL_EXEC_DEFAULT_OPS if kind == "local_exec" else _LOCAL_FILE_DEFAULT_OPS
    values = [str(op).strip().lower() for op in (operations or []) if str(op).strip()]
    allowed = values or sorted(defaults)
    out: list[str] = []
    for op in allowed:
        if op == "rename":
            op = "move"
        if op not in out:
            out.append(op)
    return out


def _operation_aliases(operation: str, context: dict[str, Any] | None = None) -> set[str]:
    op = str(operation or "").strip().lower()
    aliases = {op} if op else set()
    ctx = context or {}
    for key in ("operation", "request_operation", "runtime_operation", "mode", "action"):
        value = str(ctx.get(key) or "").strip().lower()
        if value:
            aliases.add("move" if value == "rename" else value)
    if aliases.intersection({"replace", "append", "save_as"}):
        aliases.update({"write", "edit"})
    if aliases.intersection({"copy", "move"}):
        aliases.add("read")
    if "rename" in aliases:
        aliases.add("move")
    if "exec" in aliases:
        aliases.update({"write", "copy", "move", "delete", "mkdir"})
    return aliases


def _session_grant_matches(
    grant: SessionToolAccessGrant,
    *,
    session_key: str | None,
    tool_name: str,
    operation: str,
    path: Path,
    context: dict[str, Any] | None = None,
) -> bool:
    if grant.status != "active":
        return False
    if grant.session_key and grant.session_key != session_key:
        return False
    if grant.kind == "local_file_tools" and tool_name not in _LOCAL_FILE_TOOL_NAMES:
        return False
    if grant.kind == "local_exec" and tool_name != "exec":
        return False
    granted_ops = set(_normalize_session_grant_ops(grant.kind, grant.operations))
    if not (_operation_aliases(operation, context) & granted_ops):
        return False
    resolved = path.expanduser().resolve(strict=False)
    for raw_root in grant.roots:
        root = _resolve(raw_root)
        if _is_under(resolved, root):
            return True
    return False


_FILE_LOCK_PATTERNS = (
    "winerror 32",
    "being used by another process",
    "used by another process",
    "process cannot access the file",
    "the process cannot access",
    "permissionerror: [errno 13]",
    "permissionerror: [winerror 32]",
    "另一个程序正在使用此文件",
    "该文件正由另一个进程使用",
    "文件正在被另一个进程使用",
    "进程无法访问",
)


def is_file_locked_error(value: BaseException | str | None) -> bool:
    if value is None:
        return False
    text = str(value).lower()
    return any(pattern in text for pattern in _FILE_LOCK_PATTERNS)


def make_file_blocked_interrupt(
    *,
    session_key: str | None,
    tool_name: str,
    operation: str,
    path: str | Path,
    error: BaseException | str | None = None,
    context: dict[str, Any] | None = None,
) -> FileBlockedInterrupt:
    event = FileBlockedEvent(
        event_id=_new_id("file_blocked"),
        session_key=session_key,
        tool_name=tool_name,
        operation=operation,
        path=str(_resolve(path)),
        context={
            **(context or {}),
            **({"error": str(error)} if error is not None else {}),
        },
    )
    return FileBlockedInterrupt(event)


class LocalFileSnapshotService:
    """Operation snapshots for authorized local file mutations."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = ensure_dir(root or get_runtime_subdir("tool_access"))
        self.snapshots_dir = ensure_dir(self.root / "snapshots")
        self.audit_path = self.root / "audit.jsonl"

    def _snapshot_path(self, snapshot_id: str) -> Path:
        return self.snapshots_dir / f"{snapshot_id}.json"

    def _backup_root(self, snapshot_id: str) -> Path:
        return ensure_dir(self.snapshots_dir / snapshot_id)

    def _append_audit(self, event: dict[str, Any]) -> None:
        event = {"timestamp": utc_now(), **event}
        with self.audit_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")

    def _backup(self, snapshot_id: str, path: Path) -> str | None:
        if not path.exists():
            return None
        backup = self._backup_root(snapshot_id) / f"{uuid.uuid4().hex}_{path.name}"
        if path.is_dir():
            shutil.copytree(path, backup)
        else:
            ensure_dir(backup.parent)
            shutil.copy2(path, backup)
        return str(backup)

    @staticmethod
    def _metadata(path: Path) -> dict[str, Any]:
        if not path.exists():
            return {"exists": False}
        try:
            st = path.stat()
        except OSError:
            return {"exists": True, "stat_error": True}
        return {
            "exists": True,
            "is_dir": path.is_dir(),
            "size": st.st_size,
            "mtime_ns": st.st_mtime_ns,
        }

    @staticmethod
    def _public_operation(op: dict[str, Any]) -> dict[str, Any]:
        return {
            "action": op.get("action"),
            "source": op.get("source"),
            "dest": op.get("dest"),
            "source_exists": bool(op.get("source_exists")),
            "dest_exists": bool(op.get("dest_exists")),
            "source_before": op.get("source_before") if isinstance(op.get("source_before"), dict) else None,
            "dest_before": op.get("dest_before") if isinstance(op.get("dest_before"), dict) else None,
        }

    @staticmethod
    def _path_root_candidate(path_value: Any, *, action: str, before: Any) -> str | None:
        if not isinstance(path_value, str) or not path_value.strip():
            return None
        path = Path(path_value)
        if action == "mkdir":
            return str(path)
        is_dir = before.get("is_dir") if isinstance(before, dict) else None
        return str(path if is_dir else path.parent)

    @classmethod
    def _folder_root_from_operations(cls, operations: list[dict[str, Any]]) -> str | None:
        candidates: list[str] = []
        for op in operations:
            action = str(op.get("action") or "")
            for key, before_key in (("source", "source_before"), ("dest", "dest_before")):
                candidate = cls._path_root_candidate(
                    op.get(key),
                    action=action,
                    before=op.get(before_key),
                )
                if candidate and candidate not in candidates:
                    candidates.append(candidate)
        if not candidates:
            return None
        try:
            return os.path.commonpath(candidates)
        except (OSError, ValueError):
            return None

    @classmethod
    def _is_runtime_transfer(cls, operations: list[dict[str, Any]]) -> bool:
        runtime_roots = [
            get_runtime_subdir("workspace").resolve(strict=False),
            get_runtime_subdir("media").resolve(strict=False),
            get_runtime_subdir("library").resolve(strict=False),
        ]
        for op in operations:
            for key in ("source", "dest"):
                path_value = op.get(key)
                if not isinstance(path_value, str) or not path_value.strip():
                    continue
                normalized = path_value.replace("\\", "/").lower()
                if any(marker in normalized for marker in ("/.uniflo/workspace/", "/.uniflo/media/", "/.uniflo/library/")):
                    return True
                path = Path(path_value).expanduser().resolve(strict=False)
                for root in runtime_roots:
                    try:
                        path.relative_to(root)
                        return True
                    except ValueError:
                        continue
        return False

    @classmethod
    def _public_snapshot(cls, payload: dict[str, Any], *, include_operations: bool = False) -> dict[str, Any]:
        raw_ops = payload.get("operations") if isinstance(payload.get("operations"), list) else []
        operations = [cls._public_operation(op) for op in raw_ops if isinstance(op, dict)]
        actions = []
        preview_paths = []
        for op in operations:
            action = str(op.get("action") or "").strip()
            if action and action not in actions:
                actions.append(action)
            for key in ("source", "dest"):
                path_value = op.get(key)
                if isinstance(path_value, str) and path_value and path_value not in preview_paths:
                    preview_paths.append(path_value)

        public = {
            "snapshot_id": payload.get("snapshot_id"),
            "tool_name": payload.get("tool_name"),
            "operation": payload.get("operation"),
            "grant_id": payload.get("grant_id"),
            "created_at": payload.get("created_at"),
            "restored_at": payload.get("restored_at"),
            "plan_hash": payload.get("plan_hash"),
            "operation_count": len(operations),
            "folder_root": cls._folder_root_from_operations(operations),
            "is_folder_organize": payload.get("tool_name") == "file_manage" and not cls._is_runtime_transfer(operations),
            "actions": actions,
            "preview_paths": preview_paths[:6],
        }
        if include_operations:
            public["operations"] = operations
        return public

    def create_snapshot(
        self,
        *,
        tool_name: str,
        operation: str,
        operations: list[dict[str, Any]],
        grant_id: str | None = None,
    ) -> dict[str, Any]:
        snapshot_id = _new_id("local_snapshot")
        normalized: list[dict[str, Any]] = []
        for item in operations:
            action = str(item.get("action") or operation)
            source = item.get("source")
            dest = item.get("dest") or item.get("destination")
            src_path = _resolve(source) if source else None
            dst_path = _resolve(dest) if dest else None
            backup_path = self._backup(snapshot_id, src_path) if src_path and action in {"delete", "move", "rename", "replace"} else None
            dest_backup_path = self._backup(snapshot_id, dst_path) if dst_path and dst_path.exists() and action in {"copy", "replace"} else None
            normalized.append(
                {
                    "action": action,
                    "source": str(src_path) if src_path else None,
                    "dest": str(dst_path) if dst_path else None,
                    "backup_path": backup_path,
                    "dest_backup_path": dest_backup_path,
                    "source_exists": bool(src_path and src_path.exists()),
                    "dest_exists": bool(dst_path and dst_path.exists()),
                    "source_before": self._metadata(src_path) if src_path else None,
                    "dest_before": self._metadata(dst_path) if dst_path else None,
                }
            )
        payload = {
            "snapshot_id": snapshot_id,
            "tool_name": tool_name,
            "operation": operation,
            "grant_id": grant_id,
            "created_at": utc_now(),
            "restored_at": None,
            "plan_hash": _hash_ops(normalized),
            "operations": normalized,
        }
        self._snapshot_path(snapshot_id).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self._append_audit({"type": "snapshot_created", "snapshot_id": snapshot_id, "operation": operation})
        return payload

    def list_snapshots(self, *, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for path in sorted(self.snapshots_dir.glob("local_snapshot_*.json"), reverse=True):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            items.append(self._public_snapshot(payload))
        if limit <= 0:
            return items[offset:]
        return items[offset : offset + limit]

    def get_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        path = self._snapshot_path(snapshot_id)
        if not path.is_file():
            raise KeyError(snapshot_id)
        return json.loads(path.read_text(encoding="utf-8"))

    def get_public_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        return self._public_snapshot(self.get_snapshot(snapshot_id), include_operations=True)

    def delete_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        payload = self.get_snapshot(snapshot_id)
        path = self._snapshot_path(snapshot_id)
        backup_dir = self.snapshots_dir / snapshot_id
        path.unlink()
        if backup_dir.exists():
            shutil.rmtree(backup_dir)
        self._append_audit({"type": "snapshot_deleted", "snapshot_id": snapshot_id})
        return payload

    def restore_snapshot(self, snapshot_id: str) -> dict[str, Any]:
        payload = self.get_snapshot(snapshot_id)
        conflicts: list[dict[str, Any]] = []
        for op in reversed(payload.get("operations") or []):
            action = op.get("action")
            source = Path(op["source"]) if op.get("source") else None
            dest = Path(op["dest"]) if op.get("dest") else None
            backup = Path(op["backup_path"]) if op.get("backup_path") else None
            dest_backup = Path(op["dest_backup_path"]) if op.get("dest_backup_path") else None
            try:
                if action in {"move", "rename"} and source and dest:
                    if source.exists():
                        conflicts.append({"path": str(source), "reason": "original path exists"})
                    elif dest.exists():
                        ensure_dir(source.parent)
                        shutil.move(str(dest), str(source))
                    elif backup and backup.exists():
                        ensure_dir(source.parent)
                        shutil.move(str(backup), str(source))
                    else:
                        conflicts.append({"path": str(dest), "reason": "moved path is missing"})
                elif action == "copy" and dest:
                    if dest.exists():
                        if dest.is_dir():
                            shutil.rmtree(dest)
                        else:
                            dest.unlink()
                    if dest_backup and dest_backup.exists():
                        ensure_dir(dest.parent)
                        shutil.move(str(dest_backup), str(dest))
                elif action == "mkdir" and source and source.exists() and source.is_dir():
                    try:
                        source.rmdir()
                    except OSError:
                        conflicts.append({"path": str(source), "reason": "directory is not empty"})
                elif action in {"delete", "replace"} and source and backup and backup.exists():
                    if source.exists():
                        conflicts.append({"path": str(source), "reason": "path was recreated after operation"})
                    else:
                        ensure_dir(source.parent)
                        shutil.move(str(backup), str(source))
            except OSError as exc:
                conflicts.append({"path": str(source or dest), "reason": str(exc)})
        if conflicts:
            raise LocalSnapshotConflictError(conflicts)
        payload["restored_at"] = utc_now()
        self._snapshot_path(snapshot_id).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self._append_audit({"type": "snapshot_restored", "snapshot_id": snapshot_id})
        return payload


class ToolAccessService:
    """In-process broker for tool access prompts and one-shot grants."""

    def __init__(self, *, snapshot_service: LocalFileSnapshotService | None = None) -> None:
        self.requests: dict[str, ToolAccessRequest] = {}
        self._futures: dict[str, asyncio.Future[ToolAccessGrant]] = {}
        self.file_blocked_events: dict[str, FileBlockedEvent] = {}
        self._file_blocked_futures: dict[str, asyncio.Future[bool]] = {}
        self.snapshots = snapshot_service or LocalFileSnapshotService()
        self.session_grants: dict[str, SessionToolAccessGrant] = {}

    def make_request(
        self,
        *,
        session_key: str | None,
        tool_name: str,
        operation: str,
        paths: list[str | Path],
        reason: str,
        matched_rule: str,
        context: dict[str, Any] | None = None,
    ) -> ToolAccessRequest:
        risk = "high" if operation in {"delete", "exec", "replace"} or tool_name == "exec" else "medium"
        normalized_paths = [str(_resolve(path)) for path in paths]
        ctx = dict(context or {})
        operations = ctx.get("operations")
        plan_hash = _hash_ops(operations) if isinstance(operations, list) else _hash_ops(
            [{"operation": operation, "paths": normalized_paths, "context": ctx}]
        )
        return ToolAccessRequest(
            request_id=_new_id("access_request"),
            session_key=session_key,
            tool_name=tool_name,
            operation=operation,
            paths=normalized_paths,
            reason=reason,
            matched_rule=matched_rule,
            risk_level=risk,
            context=ctx,
            expires_at=None,
            plan_hash=plan_hash,
        )

    def open_request(self, request: ToolAccessRequest) -> None:
        self.requests[request.request_id] = request
        loop = asyncio.get_running_loop()
        self._futures.setdefault(request.request_id, loop.create_future())

    async def wait_for_decision(self, request: ToolAccessRequest) -> ToolAccessGrant:
        self.open_request(request)
        future = self._futures[request.request_id]
        try:
            return await asyncio.wait_for(future, timeout=_DECISION_TIMEOUT_S)
        except asyncio.TimeoutError as exc:
            request.status = "expired"
            raise ToolAccessDenied(f"Tool access request expired: {request.request_id}") from exc

    def open_file_blocked_event(self, event: FileBlockedEvent) -> None:
        self.file_blocked_events[event.event_id] = event
        loop = asyncio.get_running_loop()
        self._file_blocked_futures.setdefault(event.event_id, loop.create_future())

    async def wait_for_file_blocked_decision(self, event: FileBlockedEvent) -> bool:
        self.open_file_blocked_event(event)
        future = self._file_blocked_futures[event.event_id]
        try:
            return bool(await asyncio.wait_for(future, timeout=_DECISION_TIMEOUT_S))
        except asyncio.TimeoutError:
            return False

    def decide_file_blocked(self, event_id: str, *, retry: bool) -> bool:
        event = self.file_blocked_events.get(event_id)
        if event is None:
            raise KeyError(event_id)
        future = self._file_blocked_futures.get(event_id)
        if future is None or future.done():
            raise RuntimeError("file blocked event is not waiting for a decision")
        future.set_result(bool(retry))
        return bool(retry)

    def decide(
        self,
        request_id: str,
        *,
        approved: bool,
        approved_by: str | None = None,
    ) -> ToolAccessGrant:
        request = self.requests.get(request_id)
        if request is None:
            raise KeyError(request_id)
        request.status = "approved" if approved else "denied"
        grant = ToolAccessGrant(
            grant_id=_new_id("access_grant"),
            request_id=request.request_id,
            session_key=request.session_key,
            tool_name=request.tool_name,
            operation=request.operation,
            paths=list(request.paths),
            context=dict(request.context),
            approved=approved,
            approved_by=approved_by,
            expires_at=None,
        )
        future = self._futures.get(request_id)
        if future is not None and not future.done():
            future.set_result(grant)
        return grant

    def create_session_grant(
        self,
        *,
        kind: str,
        session_key: str | None,
        roots: list[str | Path],
        operations: list[str] | tuple[str, ...] | None = None,
        created_by: str | None = None,
        risk_level: str | None = None,
    ) -> SessionToolAccessGrant:
        kind = str(kind or "").strip()
        if kind not in _SESSION_GRANT_KINDS:
            raise ValueError("kind must be local_file_tools or local_exec")
        if not session_key:
            raise ValueError("session_key is required for session grants")
        normalized_roots = [str(_resolve(root)) for root in roots if str(root).strip()]
        if not normalized_roots:
            raise ValueError("at least one root is required")
        grant = SessionToolAccessGrant(
            grant_id=_new_id("session_grant"),
            kind=kind,
            session_key=session_key,
            roots=normalized_roots,
            operations=_normalize_session_grant_ops(kind, operations),
            risk_level=risk_level or ("high" if kind == "local_exec" else "medium"),
            created_by=created_by,
        )
        self.session_grants[grant.grant_id] = grant
        return grant

    def create_session_grant_for_request(
        self,
        request_id: str,
        *,
        kind: str,
        roots: list[str | Path] | None = None,
        operations: list[str] | tuple[str, ...] | None = None,
        created_by: str | None = None,
    ) -> SessionToolAccessGrant:
        request = self.requests.get(request_id)
        if request is None:
            raise KeyError(request_id)
        grant_roots = list(roots or [])
        if not grant_roots:
            grant_roots = [_grant_root_for_path(path) for path in request.paths]
        return self.create_session_grant(
            kind=kind,
            session_key=request.session_key,
            roots=grant_roots,
            operations=operations or _operations_for_request(request),
            created_by=created_by,
        )

    def list_session_grants(self, *, session_key: str | None = None) -> list[dict[str, Any]]:
        items: list[SessionToolAccessGrant] = []
        for grant in self.session_grants.values():
            if grant.status != "active":
                continue
            if session_key is not None and grant.session_key not in {None, session_key}:
                continue
            items.append(grant)
        items.sort(key=lambda item: item.created_at, reverse=True)
        return [item.to_dict() for item in items]

    def delete_session_grant(self, grant_id: str) -> dict[str, Any]:
        grant = self.session_grants.get(grant_id)
        if grant is None:
            raise KeyError(grant_id)
        grant.status = "revoked"
        return grant.to_dict()

    def revoke_session_grants(self, *, session_key: str | None = None) -> int:
        count = 0
        for grant in self.session_grants.values():
            if grant.status != "active":
                continue
            if session_key is not None and grant.session_key != session_key:
                continue
            grant.status = "revoked"
            count += 1
        return count

    def active_grant_for(
        self,
        *,
        session_key: str | None,
        tool_name: str,
        operation: str,
        path: str | Path,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        resolved = _resolve(path)
        for grant in self.session_grants.values():
            if _session_grant_matches(
                grant,
                session_key=session_key,
                tool_name=tool_name,
                operation=operation,
                path=resolved,
                context=context,
            ):
                grant.last_used_at = utc_now()
                return grant.to_dict()
        return None

    def active_exec_grant_roots(self, *, session_key: str | None) -> list[str]:
        roots: list[str] = []
        for grant in self.session_grants.values():
            if grant.status != "active" or grant.kind != "local_exec":
                continue
            if grant.session_key and grant.session_key != session_key:
                continue
            for root in grant.roots:
                if root not in roots:
                    roots.append(root)
        return roots

    def active_exec_grant_operations(self, *, session_key: str | None) -> list[str]:
        ops: list[str] = []
        for grant in self.session_grants.values():
            if grant.status != "active" or grant.kind != "local_exec":
                continue
            if grant.session_key and grant.session_key != session_key:
                continue
            for op in _normalize_session_grant_ops(grant.kind, grant.operations):
                if op not in ops:
                    ops.append(op)
        return ops

    def get_request(self, request_id: str) -> dict[str, Any]:
        request = self.requests.get(request_id)
        if request is None:
            raise KeyError(request_id)
        return request.to_dict()

    def list_requests(self) -> list[dict[str, Any]]:
        return [req.to_dict() for req in self.requests.values()]


def _grant_root_for_path(path: str | Path) -> str:
    resolved = _resolve(path)
    if resolved.exists() and resolved.is_dir():
        return str(resolved)
    if resolved.suffix:
        return str(resolved.parent)
    return str(resolved)


def _operations_for_request(request: ToolAccessRequest) -> list[str]:
    if request.tool_name == "exec":
        return sorted(_LOCAL_EXEC_DEFAULT_OPS)
    aliases = _operation_aliases(request.operation, request.context)
    if not aliases:
        return sorted(_LOCAL_FILE_DEFAULT_OPS)
    return sorted(op for op in aliases if op in _LOCAL_FILE_DEFAULT_OPS)
