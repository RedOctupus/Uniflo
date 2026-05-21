"""Structured workspace file operations (mkdir, copy, move, delete, stat) with audit logging."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from uniflo.agent.tool_access import is_file_locked_error, make_file_blocked_interrupt
from uniflo.agent.tools.base import tool_parameters
from uniflo.agent.tools.filesystem import _FsTool
from uniflo.agent.tools.schema import BooleanSchema, IntegerSchema, StringSchema, tool_parameters_schema

AUDIT_GENESIS = "0" * 64
_PENDING_TTL_S = 900


def _blocked_system_path(path: Path) -> bool:
    """Block obvious system paths when tools are not sandboxed to workspace only."""
    try:
        r = path.resolve()
    except (OSError, ValueError):
        return False
    parts = r.parts
    if sys.platform == "win32":
        s = str(r).replace("\\", "/").lower()
        blocked = (
            "c:/windows/",
            "c:/windows/system32/",
            "c:/windows/syswow64/",
            "c:/program files/",
            "c:/program files (x86)/",
            "c:/programdata/",
        )
        return any(s.startswith(p) for p in blocked)
    if parts and parts[0] == "/":
        if len(parts) >= 2 and parts[1] == "System":
            return True
        # macOS often resolves /var → /private/var
        if len(parts) >= 3 and parts[1] == "var" and parts[2] == "log":
            return True
        if (
            len(parts) >= 4
            and parts[1] == "private"
            and parts[2] == "var"
            and parts[3] == "log"
        ):
            return True
        if len(parts) >= 3 and parts[1] == "usr" and parts[2] == "lib":
            return True
        if len(parts) >= 3 and parts[1] == "etc":
            return True
        if len(parts) >= 4 and parts[1] == "private" and parts[2] == "etc":
            return True
        posix = r.as_posix()
        prefixes = (
            "/etc",
            "/sys/",
            "/proc/",
            "/dev/",
            "/boot/",
            "/lib/",
            "/lib64/",
            "/usr/lib",
            "/usr/local/lib",
            "/var/log/",
            "/bin/",
            "/sbin/",
        )
        for pfx in prefixes:
            if posix == pfx.rstrip("/") or posix.startswith(pfx):
                return True
        if len(parts) >= 2:
            head = parts[1].lower()
            if head in {"etc", "sys", "proc", "dev", "boot"}:
                return True
    return False


def _iso_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _audit_rel(workspace: Path, p: Path) -> str:
    try:
        return p.resolve().relative_to(workspace.resolve()).as_posix()
    except ValueError:
        return p.resolve().as_posix()


def _append_audit(workspace: Path | None, entry: dict[str, Any]) -> None:
    """Append one JSON line with chain_hash; chmod 600 on Unix."""
    if workspace is None:
        return
    try:
        log_dir = workspace / ".uniflo"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "file_manager_audit.jsonl"
        prev_line = ""
        if log_file.exists():
            text = log_file.read_text(encoding="utf-8")
            lines = [ln for ln in text.splitlines() if ln.strip()]
            if lines:
                prev_line = lines[-1].strip()
        entry.setdefault("timestamp", _iso_timestamp())
        if prev_line:
            entry["chain_hash"] = hashlib.sha256(prev_line.encode("utf-8")).hexdigest()
        else:
            entry["chain_hash"] = AUDIT_GENESIS
        raw = json.dumps(entry, ensure_ascii=False, sort_keys=True)
        with log_file.open("a", encoding="utf-8") as f:
            f.write(raw + "\n")
        if sys.platform != "win32":
            try:
                os.chmod(log_file, 0o600)
            except OSError:
                pass
    except OSError:
        pass


def _audit_tail(workspace: Path | None, limit: int) -> str:
    if workspace is None:
        return "Error: audit_tail requires a workspace"
    log_file = workspace / ".uniflo" / "file_manager_audit.jsonl"
    if not log_file.is_file():
        return "(audit log empty)"
    lines = log_file.read_text(encoding="utf-8").splitlines()
    tail = lines[-limit:] if limit > 0 else []
    out: list[str] = []
    for ln in tail:
        try:
            obj = json.loads(ln)
        except json.JSONDecodeError:
            out.append(ln[:200])
            continue
        summary = {
            "timestamp": obj.get("timestamp"),
            "session_key": obj.get("session_key"),
            "action": obj.get("action"),
            "source": obj.get("source"),
            "destination": obj.get("destination"),
            "result": obj.get("result"),
            "chain_hash": (obj.get("chain_hash") or "")[:16] + "…",
        }
        out.append(json.dumps(summary, ensure_ascii=False))
    return "Recent audit entries (most recent last):\n" + "\n".join(out)


def _pending_path(workspace: Path) -> Path:
    return workspace / ".uniflo" / "file_manage_pending.json"


def _load_pending(workspace: Path) -> dict[str, Any]:
    p = _pending_path(workspace)
    if not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _consume_pending_token(workspace: Path | None, cid: str | None) -> None:
    if not workspace or not cid:
        return
    data = _load_pending(workspace)
    if cid not in data:
        return
    data.pop(cid, None)
    _save_pending(workspace, data)


def _save_pending(workspace: Path, data: dict[str, Any]) -> None:
    d = workspace / ".uniflo"
    d.mkdir(parents=True, exist_ok=True)
    path = _pending_path(workspace)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)
    if sys.platform != "win32":
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass


def _prune_pending(workspace: Path) -> dict[str, Any]:
    data = _load_pending(workspace)
    now = time.time()
    cleaned = {k: v for k, v in data.items() if isinstance(v, dict) and v.get("expires_at", 0) > now}
    if cleaned != data:
        _save_pending(workspace, cleaned)
    return cleaned


def _pending_record(
    action: str,
    path_s: str,
    dest_s: str | None,
    recursive: bool,
    dry_run: bool,
    allow_audit_delete: bool,
) -> dict[str, Any]:
    return {
        "action": action,
        "path": path_s,
        "dest": dest_s,
        "recursive": recursive,
        "dry_run": dry_run,
        "allow_audit_delete": allow_audit_delete,
        "expires_at": time.time() + _PENDING_TTL_S,
    }


def _pending_matches(stored: dict[str, Any], expected: dict[str, Any]) -> bool:
    """Match pending intent; allow_audit_delete may be upgraded on the second call."""
    keys = ("action", "path", "dest", "recursive", "dry_run")
    return all(stored.get(k) == expected.get(k) for k in keys)


def _confirmation_block(
    confirmation_id: str,
    risk: str,
    items_preview: list[str],
    summary: str,
) -> str:
    payload = {
        "confirmation_id": confirmation_id,
        "risk": risk,
        "items_preview": items_preview[:8],
        "summary": summary[:2000],
    }
    return (
        ":::file_manage_confirmation_required\n"
        + json.dumps(payload, ensure_ascii=False)
        + "\n"
    )


def _under_workspace_uniflo(workspace: Path, path: Path) -> bool:
    try:
        root = (workspace.resolve() / ".uniflo").resolve()
        path.resolve().relative_to(root)
        return True
    except ValueError:
        return False


def _delete_preview(workspace: Path, src: Path, recursive: bool) -> tuple[list[str], str]:
    rel = _audit_rel(workspace, src)
    if src.is_file() or not src.exists():
        return [rel], f"delete file or empty path: {rel}"
    if not recursive:
        children = list(src.iterdir())
        examples = [_audit_rel(workspace, x) for x in children[:5]]
        return examples, f"non-empty directory ({len(children)} items): {rel}"
    # recursive: shallow sample of files
    samples: list[str] = []
    count = 0
    for p in src.rglob("*"):
        if p.is_file():
            count += 1
            if len(samples) < 5:
                samples.append(_audit_rel(workspace, p))
    extra = f" (+{count} files under tree)" if count > 5 else ""
    return samples, f"recursive delete tree: {rel}{extra}"


def _copy_would_overwrite(src: Path, dst: Path) -> bool:
    if src.is_file():
        if dst.exists() and dst.is_dir():
            t = dst / src.name
            return t.exists()
        return dst.exists()
    if src.is_dir():
        if dst.exists() and dst.is_dir():
            t = dst / src.name
            return t.exists()
        return dst.exists()
    return False


def _move_would_overwrite(src: Path, dst: Path) -> bool:
    if dst.exists():
        if dst.is_file():
            return True
        if dst.is_dir() and (dst / src.name).exists():
            return True
    return False


def _copy_destination(src: Path, dst: Path) -> Path:
    if dst.exists() and dst.is_dir():
        return dst / src.name
    return dst


def _move_destination(src: Path, dst: Path) -> Path:
    if dst.exists() and dst.is_dir() and not (dst / src.name).exists():
        return dst / src.name
    return dst


@tool_parameters(
    tool_parameters_schema(
        action=StringSchema(
            "Operation: mkdir | copy | move | delete | stat | audit_tail",
            enum=("mkdir", "copy", "move", "delete", "stat", "audit_tail"),
        ),
        path=StringSchema(
            "Primary path: directory to create; source file/dir for copy, move, delete; path for stat",
            nullable=True,
        ),
        dest=StringSchema(
            "Target path for copy or move only (destination file or directory)",
            nullable=True,
        ),
        recursive=BooleanSchema(
            description="For delete: remove directories recursively (required if directory non-empty)",
            default=False,
        ),
        confirmed=BooleanSchema(
            description=(
                "Must be true after user confirms for delete, recursive delete, "
                "or when overwriting an existing destination for copy/move"
            ),
            default=False,
        ),
        dry_run=BooleanSchema(
            description="If true, validate paths only and describe planned steps without mutating disk",
            default=False,
        ),
        confirmation_id=StringSchema(
            description="Second-phase token matching pending confirmation from a prior response",
            nullable=True,
        ),
        allow_audit_delete=BooleanSchema(
            description="Extra acknowledgement for deletes under workspace/.uniflo (audit metadata)",
            default=False,
        ),
        limit=IntegerSchema(
            20,
            description="For audit_tail: max recent JSON lines to summarize",
            minimum=1,
            maximum=500,
        ),
        required=["action"],
    )
)
class FileManageTool(_FsTool):
    """Auditable copy/move/delete/mkdir/stat within allowed paths."""

    @property
    def name(self) -> str:
        return "file_manage"

    @property
    def description(self) -> str:
        return (
            "Manage files by metadata only (mkdir, copy, move, delete, stat, audit_tail). "
            "Preferred tool for organizing local folders: create category directories, "
            "copy files, move files, rename files, and delete files after authorization. "
            "Prefer this over exec/shell rm/mv/cp so Uniflo can apply policy checks, "
            "create snapshots, and write audit logs. "
            "Destructive actions return a structured confirmation block; retry with "
            "confirmation_id and confirmed=true after ask_user."
        )

    @property
    def exclusive(self) -> bool:
        return True

    async def execute(
        self,
        action: str | None = None,
        path: str | None = None,
        dest: str | None = None,
        recursive: bool = False,
        confirmed: bool = False,
        dry_run: bool = False,
        confirmation_id: str | None = None,
        allow_audit_delete: bool = False,
        limit: int = 20,
        **kwargs: Any,
    ) -> str:
        ws = self._workspace
        session_key = kwargs.get("_runtime_session_key")
        access_grant = kwargs.get("_access_grant")
        access_grant_id = (
            access_grant.get("grant_id")
            if isinstance(access_grant, dict)
            else getattr(access_grant, "grant_id", None)
        )

        def audit_and_return(result: str, details: str, **extra: Any) -> str:
            src_s = extra.pop("source", None)
            dst_s = extra.pop("destination", None)
            entry: dict[str, Any] = {
                "tool": "file_manage",
                "session_key": session_key,
                "action": action,
                "source": src_s,
                "destination": dst_s,
                "result": result,
                "details": details[:2000],
                "confirmation_id": confirmation_id,
                **extra,
            }
            _append_audit(ws, entry)
            return details

        if not action:
            return audit_and_return("error", "Error: action is required", source=None, destination=None)

        if action == "audit_tail":
            return _audit_tail(ws, limit)

        if not path or not str(path).strip():
            return audit_and_return("error", "Error: path is required", source=None, destination=None)

        dst_res: Path | None = None
        operation = {
            "stat": "stat",
            "mkdir": "mkdir",
            "copy": "read",
            "move": "move",
            "delete": "delete",
        }.get(action, "stat")
        request_context = {
            "action": action,
            "request_operation": action,
            "additional_paths": [dest] if dest else [],
            "operations": [
                {
                    "action": action,
                    "source": path,
                    **({"dest": dest} if dest else {}),
                }
            ],
        }
        try:
            src = self._resolve(
                path,
                operation,  # type: ignore[arg-type]
                grant=access_grant,
                session_key=session_key,
                context=request_context,
            )
        except PermissionError as e:
            return audit_and_return("error", f"Error: {e}", source=str(path), destination=dest)

        source_audit = _audit_rel(ws, src) if ws else src.as_posix()

        if _blocked_system_path(src):
            return audit_and_return(
                "blocked",
                f"Error: Refusing system path: {path}",
                source=source_audit,
                destination=None,
            )

        if action in {"copy", "move"}:
            if not dest or not str(dest).strip():
                return audit_and_return(
                    "error",
                    "Error: dest is required for copy and move",
                    source=source_audit,
                    destination=None,
                )
            try:
                dst_res = self._resolve(
                    dest,
                    action,  # type: ignore[arg-type]
                    grant=access_grant,
                    session_key=session_key,
                    context=request_context,
                )
            except PermissionError as e:
                return audit_and_return(
                    "error",
                    f"Error: {e}",
                    source=source_audit,
                    destination=str(dest),
                )
            if _blocked_system_path(dst_res):
                return audit_and_return(
                    "blocked",
                    f"Error: Refusing system path: {dest}",
                    source=source_audit,
                    destination=_audit_rel(ws, dst_res) if ws else dst_res.as_posix(),
                )

        dest_audit = _audit_rel(ws, dst_res) if (ws and dst_res) else (dst_res.as_posix() if dst_res else None)

        if access_grant is None and self._tool_access_service is not None:
            candidates = [src]
            if dst_res is not None:
                candidates.append(dst_res)
            for candidate in candidates:
                active_grant = self._tool_access_service.active_grant_for(
                    session_key=session_key,
                    tool_name=self.name,
                    operation=action,
                    path=candidate,
                    context=request_context,
                )
                if active_grant:
                    access_grant = active_grant
                    access_grant_id = active_grant.get("grant_id")
                    break

        operation_subtype: str | None = None
        if action == "move" and dst_res is not None:
            operation_subtype = (
                "rename" if src.parent.resolve() == dst_res.parent.resolve() else "move"
            )

        # --- pending validation for mutating high-risk ops ---
        expected_pending = _pending_record(
            action or "",
            source_audit,
            dest_audit,
            recursive,
            dry_run,
            allow_audit_delete,
        )
        cid = (confirmation_id or "").strip() or None

        def validate_or_block() -> str | None:
            if not cid:
                return None
            pending = _prune_pending(ws) if ws else {}
            rec = pending.get(cid)
            if not rec:
                return audit_and_return(
                    "blocked",
                    "Error: unknown or expired confirmation_id",
                    source=source_audit,
                    destination=dest_audit,
                    operation_subtype=operation_subtype,
                )
            if not _pending_matches(rec, expected_pending):
                return audit_and_return(
                    "blocked",
                    "Error: parameters do not match pending confirmation",
                    source=source_audit,
                    destination=dest_audit,
                    operation_subtype=operation_subtype,
                )
            return None

        def snapshot_local(action_name: str, *, source: Path | None = None, destination: Path | None = None) -> str | None:
            if not access_grant or self._tool_access_service is None:
                return None
            ops: list[dict[str, Any]] = [{"action": action_name}]
            if source is not None:
                ops[0]["source"] = str(source)
            if destination is not None:
                ops[0]["dest"] = str(destination)
            try:
                payload = self._tool_access_service.snapshots.create_snapshot(
                    tool_name="file_manage",
                    operation=action_name,
                    operations=ops,
                    grant_id=str(access_grant_id) if access_grant_id else None,
                )
                return str(payload.get("snapshot_id") or "")
            except Exception:
                return None

        # --- stat ---
        if action == "stat":
            if not src.exists():
                return audit_and_return(
                    "error",
                    f"Error: Path not found: {path}",
                    source=source_audit,
                    destination=None,
                )
            try:
                st = src.stat()
            except OSError as e:
                return audit_and_return(
                    "error",
                    f"Error: stat failed: {e}",
                    source=source_audit,
                    destination=None,
                )
            kind = "dir" if src.is_dir() else "file"
            msg = (
                f"{kind}: {source_audit}\n"
                f"size_bytes={st.st_size}\n"
                f"mtime={st.st_mtime_ns}\n"
                f"mode={oct(st.st_mode)}"
            )
            return audit_and_return("success", msg, source=source_audit, destination=None)

        # --- mkdir ---
        if action == "mkdir":
            if dry_run:
                return audit_and_return(
                    "dry_run",
                    f"Would create directory: {source_audit}",
                    source=source_audit,
                    destination=None,
                )
            try:
                snapshot_id = snapshot_local("mkdir", source=src)
                src.mkdir(parents=True, exist_ok=True)
            except OSError as e:
                if access_grant and is_file_locked_error(e):
                    raise make_file_blocked_interrupt(
                        session_key=session_key,
                        tool_name="file_manage",
                        operation="mkdir",
                        path=src,
                        error=e,
                        context=request_context,
                    )
                return audit_and_return(
                    "error",
                    f"Error: mkdir failed: {e}",
                    source=source_audit,
                    destination=None,
                )
            return audit_and_return(
                "success",
                f"Created directory: {source_audit}",
                source=source_audit,
                destination=None,
                snapshot_id=snapshot_id,
            )

        # --- delete ---
        if action == "delete":
            uniflo_sensitive = bool(ws and _under_workspace_uniflo(ws, src))
            items_preview, summary = _delete_preview(ws, src, recursive)
            risk = "audit_zone_delete" if uniflo_sensitive else (
                "recursive_delete" if recursive or src.is_dir() else "delete"
            )

            if uniflo_sensitive and not allow_audit_delete:
                cid_new = secrets.token_urlsafe(18)
                pending_data = _prune_pending(ws) if ws else {}
                pending_data[cid_new] = _pending_record(
                    "delete",
                    source_audit,
                    None,
                    recursive,
                    dry_run,
                    False,
                )
                if ws:
                    _save_pending(ws, pending_data)
                msg = _confirmation_block(
                    cid_new,
                    risk,
                    items_preview,
                    "Delete under .uniflo: next call must use confirmed=true, "
                    "this confirmation_id, and allow_audit_delete=true.",
                )
                return audit_and_return(
                    "blocked",
                    msg.strip(),
                    source=source_audit,
                    destination=None,
                    operation_subtype=None,
                )

            needs_confirm = not bool(access_grant)
            if dry_run:
                return audit_and_return(
                    "dry_run",
                    f"[dry_run] {summary}",
                    source=source_audit,
                    destination=None,
                    operation_subtype=None,
                )

            if needs_confirm:
                if confirmed and cid:
                    if uniflo_sensitive and not allow_audit_delete:
                        return audit_and_return(
                            "blocked",
                            "Error: delete under .uniflo requires allow_audit_delete=true with confirmation",
                            source=source_audit,
                            destination=None,
                        )
                    block = validate_or_block()
                    if block:
                        return block
                elif confirmed and not cid:
                    return audit_and_return(
                        "blocked",
                        "Error: high-risk delete requires confirmation_id from the pending step",
                        source=source_audit,
                        destination=None,
                    )
                elif not confirmed:
                    cid_new = secrets.token_urlsafe(18)
                    pending_data = _prune_pending(ws) if ws else {}
                    pending_data[cid_new] = _pending_record(
                        "delete",
                        source_audit,
                        None,
                        recursive,
                        dry_run,
                        allow_audit_delete,
                    )
                    if ws:
                        _save_pending(ws, pending_data)
                    msg = _confirmation_block(cid_new, risk, items_preview, summary)
                    return audit_and_return(
                        "blocked",
                        msg.strip(),
                        source=source_audit,
                        destination=None,
                    )

            if not src.exists():
                return audit_and_return(
                    "error",
                    f"Error: Path not found: {path}",
                    source=source_audit,
                    destination=None,
                )
            if src.is_dir():
                if any(src.iterdir()) and not recursive:
                    return audit_and_return(
                        "error",
                        "Error: Directory not empty; use recursive=true for recursive delete",
                        source=source_audit,
                        destination=None,
                    )
            if cid and ws:
                _consume_pending_token(ws, cid)
            rel = source_audit
            try:
                snapshot_id = snapshot_local("delete", source=src)
                if src.is_dir():
                    if recursive:
                        shutil.rmtree(src)
                    else:
                        src.rmdir()
                else:
                    src.unlink()
            except OSError as e:
                if access_grant and is_file_locked_error(e):
                    raise make_file_blocked_interrupt(
                        session_key=session_key,
                        tool_name="file_manage",
                        operation="delete",
                        path=src,
                        error=e,
                        context=request_context,
                    )
                return audit_and_return(
                    "error",
                    f"Error: delete failed: {e}",
                    source=source_audit,
                    destination=None,
                )
            return audit_and_return(
                "success",
                f"Deleted: {rel}",
                source=source_audit,
                destination=None,
                snapshot_id=snapshot_id,
            )

        if action not in {"copy", "move"}:
            return audit_and_return(
                "error",
                f"Error: Unknown action: {action}",
                source=source_audit,
                destination=dest_audit,
            )

        assert dst_res is not None

        overwrite = (
            _copy_would_overwrite(src, dst_res)
            if action == "copy"
            else _move_would_overwrite(src, dst_res)
        )
        risk = "overwrite"

        if dry_run:
            verb = "copy" if action == "copy" else "move"
            ow = " (would overwrite existing)" if overwrite else ""
            return audit_and_return(
                "dry_run",
                f"[dry_run] would {verb} {source_audit} -> {dest_audit}{ow}",
                source=source_audit,
                destination=dest_audit,
                operation_subtype=operation_subtype,
            )

        if overwrite and not access_grant:
            if confirmed and cid:
                block = validate_or_block()
                if block:
                    return block
            elif confirmed and not cid:
                return audit_and_return(
                    "blocked",
                    "Error: overwrite requires confirmation_id from the pending step",
                    source=source_audit,
                    destination=dest_audit,
                    operation_subtype=operation_subtype,
                )
            elif not confirmed:
                cid_new = secrets.token_urlsafe(18)
                pending_data = _prune_pending(ws) if ws else {}
                pending_data[cid_new] = _pending_record(
                    action,
                    source_audit,
                    dest_audit,
                    recursive,
                    dry_run,
                    allow_audit_delete,
                )
                if ws:
                    _save_pending(ws, pending_data)
                preview = [source_audit, dest_audit]
                msg = _confirmation_block(
                    cid_new,
                    risk,
                    preview,
                    f"{action} would overwrite an existing destination",
                )
                return audit_and_return(
                    "blocked",
                    msg.strip(),
                    source=source_audit,
                    destination=dest_audit,
                    operation_subtype=operation_subtype,
                )

        if cid and ws and overwrite:
            _consume_pending_token(ws, cid)

        # --- copy / move execution (no overwrite or overwrite confirmed) ---
        if action == "copy":
            if not src.exists():
                return audit_and_return(
                    "error",
                    f"Error: Source not found: {path}",
                    source=source_audit,
                    destination=dest_audit,
                )
            dest_out: Path
            try:
                snapshot_id = snapshot_local("copy", source=src, destination=_copy_destination(src, dst_res))
                if src.is_file():
                    if dst_res.exists() and dst_res.is_dir():
                        target = dst_res / src.name
                        if target.exists() and not confirmed:
                            # unreachable if overwrite branch ran; safety fallthrough
                            return audit_and_return(
                                "blocked",
                                "Error: destination file exists; confirm overwrite via confirmation flow",
                                source=source_audit,
                                destination=dest_audit,
                            )
                        shutil.copy2(src, target)
                        dest_out = target
                    else:
                        if dst_res.exists() and not confirmed:
                            return audit_and_return(
                                "blocked",
                                "Error: destination exists; confirm overwrite via confirmation flow",
                                source=source_audit,
                                destination=dest_audit,
                            )
                        dst_res.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src, dst_res)
                        dest_out = dst_res
                elif src.is_dir():
                    if dst_res.exists() and dst_res.is_file():
                        return audit_and_return(
                            "error",
                            "Error: Cannot copy directory onto a file",
                            source=source_audit,
                            destination=dest_audit,
                        )
                    if dst_res.exists() and dst_res.is_dir():
                        target = dst_res / src.name
                        if target.exists():
                            shutil.rmtree(target)
                        shutil.copytree(src, target)
                        dest_out = target
                    else:
                        dst_res.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copytree(src, dst_res)
                        dest_out = dst_res
                else:
                    return audit_and_return(
                        "error",
                        f"Error: Source not found: {path}",
                        source=source_audit,
                        destination=dest_audit,
                    )
            except OSError as e:
                if access_grant and is_file_locked_error(e):
                    raise make_file_blocked_interrupt(
                        session_key=session_key,
                        tool_name="file_manage",
                        operation="copy",
                        path=dst_res,
                        error=e,
                        context=request_context,
                    )
                return audit_and_return(
                    "error",
                    f"Error: copy failed: {e}",
                    source=source_audit,
                    destination=dest_audit,
                )
            return audit_and_return(
                "success",
                f"OK copy: {source_audit} -> {_audit_rel(ws, dest_out) if ws else dest_out.as_posix()}",
                source=source_audit,
                destination=_audit_rel(ws, dest_out) if ws else dest_out.as_posix(),
                snapshot_id=snapshot_id,
            )

        if dst_res.exists() and not access_grant:
            if dst_res.is_file():
                if not confirmed:
                    return audit_and_return(
                        "blocked",
                        "Error: move target exists; use confirmation flow",
                        source=source_audit,
                        destination=dest_audit,
                        operation_subtype=operation_subtype,
                    )
            elif dst_res.is_dir() and (dst_res / src.name).exists():
                if not confirmed:
                    return audit_and_return(
                        "blocked",
                        "Error: destination already contains this name; use confirmation flow",
                        source=source_audit,
                        destination=dest_audit,
                        operation_subtype=operation_subtype,
                    )

        try:
            dst_res.parent.mkdir(parents=True, exist_ok=True)
            snapshot_id = snapshot_local(action or "move", source=src, destination=_move_destination(src, dst_res))
            final = shutil.move(str(src), str(dst_res))
        except OSError as e:
            if access_grant and is_file_locked_error(e):
                raise make_file_blocked_interrupt(
                    session_key=session_key,
                    tool_name="file_manage",
                    operation=action or "move",
                    path=dst_res,
                    error=e,
                    context=request_context,
                )
            return audit_and_return(
                "error",
                f"Error: move failed: {e}",
                source=source_audit,
                destination=dest_audit,
                operation_subtype=operation_subtype,
            )
        final_p = Path(final)
        return audit_and_return(
            "success",
            f"OK move -> {_audit_rel(ws, final_p) if ws else final_p.as_posix()}",
            source=source_audit,
            destination=_audit_rel(ws, final_p) if ws else final_p.as_posix(),
            operation_subtype=operation_subtype,
            snapshot_id=snapshot_id,
        )
