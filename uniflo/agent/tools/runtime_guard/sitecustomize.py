"""Python runtime guard injected into agent exec subprocesses.

The guard is intentionally narrow: it blocks Python file mutations outside the
workspace unless ExecTool supplied an exact one-shot grant. It does not sandbox
reads or native subprocesses.
"""

from __future__ import annotations

import builtins
import io
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any, Callable


_SENTINEL = "__UNIFLO_RUNTIME_GUARD__"
_ENABLED = os.environ.get("UNIFLO_RUNTIME_GUARD") == "1"
_SUSPENDED = 0


def _load_json_env(name: str, default: Any) -> Any:
    raw = os.environ.get(name)
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _resolve(path: Any) -> Path | None:
    if isinstance(path, int):
        return None
    try:
        return Path(path).expanduser().resolve(strict=False)
    except Exception:
        return None


def _unique_paths(paths: list[Any]) -> list[Path]:
    out: list[Path] = []
    seen: set[str] = set()
    for item in paths:
        resolved = _resolve(item)
        if resolved is None:
            continue
        key = str(resolved)
        if key not in seen:
            seen.add(key)
            out.append(resolved)
    return out


def _is_under(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


_WORKSPACE = _resolve(os.environ.get("UNIFLO_WORKSPACE_ROOT") or "")
_ALLOW_ROOTS = _unique_paths([_WORKSPACE, *_load_json_env("UNIFLO_RUNTIME_ALLOW_ROOTS", [])])
_GRANT_PATHS = _unique_paths(_load_json_env("UNIFLO_EXEC_GRANT_PATHS", []))
_GRANT_ROOTS = _unique_paths(_load_json_env("UNIFLO_EXEC_GRANT_ROOTS", []))
_GRANT_OPS = {str(op) for op in _load_json_env("UNIFLO_EXEC_GRANT_OPS", []) if op}
_LIBRARY_ROOT = _resolve(os.environ.get("UNIFLO_LIBRARY_ROOT") or "")

_SECRET_NAMES = {
    ".env",
    "auth.json",
    "credentials.json",
    "credential.json",
    "secrets.json",
    "secret.json",
    "id_rsa",
    "id_dsa",
    "id_ecdsa",
    "id_ed25519",
}
_SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx")
_SECRET_GLOBS = (".env.", "token", "secret")


def _is_secret_path(path: Path) -> bool:
    name = path.name.lower()
    if name in _SECRET_NAMES or name.endswith(_SECRET_SUFFIXES):
        return True
    return any(marker in name for marker in _SECRET_GLOBS)


def _is_system_path(path: Path) -> bool:
    parts = [part.lower() for part in path.parts]
    if os.name == "nt":
        raw = str(path).lower()
        return (
            raw.startswith("c:\\windows")
            or raw.startswith("c:\\program files")
            or raw.startswith("c:\\program files (x86)")
        )
    return bool(parts and parts[0] == "/" and len(parts) > 1 and parts[1] in {"etc", "proc", "dev", "sys"})


def _op_allowed(operation: str) -> bool:
    if not _GRANT_OPS:
        return True
    if operation in _GRANT_OPS:
        return True
    if operation == "write" and _GRANT_OPS.intersection({"copy", "move", "write"}):
        return True
    if operation == "mkdir" and _GRANT_OPS.intersection({"copy", "move", "mkdir"}):
        return True
    return False


def _is_granted(path: Path, operation: str) -> bool:
    if not _op_allowed(operation):
        return False
    if any(path == grant_path for grant_path in _GRANT_PATHS):
        return True
    return any(_is_under(path, grant_root) for grant_root in _GRANT_ROOTS)


def _emit(payload: dict[str, Any]) -> None:
    try:
        sys.stderr.write(_SENTINEL + json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
        sys.stderr.flush()
    except Exception:
        pass


def _blocked(path: Path, operation: str, rule: str, requestable: bool, reason: str) -> None:
    _emit(
        {
            "path": str(path),
            "operation": operation,
            "matched_rule": rule,
            "requestable": requestable,
            "reason": reason,
        }
    )
    raise PermissionError(f"Uniflo runtime guard blocked {operation} outside workspace: {path}")


def _check(path_value: Any, operation: str) -> None:
    if not _ENABLED or _SUSPENDED:
        return
    path = _resolve(path_value)
    if path is None or not path.is_absolute():
        return
    if any(_is_under(path, root) for root in _ALLOW_ROOTS):
        return
    if _is_granted(path, operation):
        return
    if _is_secret_path(path):
        _blocked(path, operation, "deny.secret", False, "secret-looking files are blocked")
    if _is_system_path(path):
        _blocked(path, operation, "deny.system_path", False, "system paths are blocked")
    if _LIBRARY_ROOT is not None and _is_under(path, _LIBRARY_ROOT):
        _blocked(
            path,
            operation,
            "deny.library.direct_tool_access",
            False,
            "library files must be accessed through library tools",
        )
    _blocked(
        path,
        operation,
        "deny.exec.runtime_external_path",
        True,
        "Python code may directly operate on local files outside the workspace",
    )


def _mutating_mode(mode: Any) -> bool:
    text = str(mode or "r")
    return any(flag in text for flag in ("w", "a", "x", "+"))


def _suspend_guard(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    global _SUSPENDED
    _SUSPENDED += 1
    try:
        return fn(*args, **kwargs)
    finally:
        _SUSPENDED -= 1


if _ENABLED:
    _orig_open = builtins.open
    _orig_io_open = io.open
    _orig_os_remove = os.remove
    _orig_os_unlink = os.unlink
    _orig_os_rmdir = os.rmdir
    _orig_os_mkdir = os.mkdir
    _orig_os_makedirs = os.makedirs
    _orig_os_rename = os.rename
    _orig_os_replace = os.replace
    _orig_shutil_copyfile = shutil.copyfile
    _orig_shutil_copy = shutil.copy
    _orig_shutil_copy2 = shutil.copy2
    _orig_shutil_copytree = shutil.copytree
    _orig_shutil_move = shutil.move
    _orig_shutil_rmtree = shutil.rmtree
    _orig_path_open = Path.open
    _orig_path_write_text = Path.write_text
    _orig_path_write_bytes = Path.write_bytes
    _orig_path_touch = Path.touch
    _orig_path_mkdir = Path.mkdir
    _orig_path_unlink = Path.unlink
    _orig_path_rmdir = Path.rmdir
    _orig_path_rename = Path.rename
    _orig_path_replace = Path.replace

    def _guarded_open(file: Any, mode: Any = "r", *args: Any, **kwargs: Any) -> Any:
        if _mutating_mode(mode):
            _check(file, "write")
        return _orig_open(file, mode, *args, **kwargs)

    def _guarded_io_open(file: Any, mode: Any = "r", *args: Any, **kwargs: Any) -> Any:
        if _mutating_mode(mode):
            _check(file, "write")
        return _orig_io_open(file, mode, *args, **kwargs)

    def _guarded_remove(path: Any, *args: Any, **kwargs: Any) -> Any:
        _check(path, "delete")
        return _orig_os_remove(path, *args, **kwargs)

    def _guarded_unlink(path: Any, *args: Any, **kwargs: Any) -> Any:
        _check(path, "delete")
        return _orig_os_unlink(path, *args, **kwargs)

    def _guarded_rmdir(path: Any, *args: Any, **kwargs: Any) -> Any:
        _check(path, "delete")
        return _orig_os_rmdir(path, *args, **kwargs)

    def _guarded_mkdir(path: Any, *args: Any, **kwargs: Any) -> Any:
        _check(path, "mkdir")
        return _orig_os_mkdir(path, *args, **kwargs)

    def _guarded_makedirs(name: Any, *args: Any, **kwargs: Any) -> Any:
        _check(name, "mkdir")
        return _orig_os_makedirs(name, *args, **kwargs)

    def _guarded_rename(src: Any, dst: Any, *args: Any, **kwargs: Any) -> Any:
        _check(src, "move")
        _check(dst, "move")
        return _orig_os_rename(src, dst, *args, **kwargs)

    def _guarded_replace(src: Any, dst: Any, *args: Any, **kwargs: Any) -> Any:
        _check(src, "move")
        _check(dst, "move")
        return _orig_os_replace(src, dst, *args, **kwargs)

    def _guarded_copyfile(src: Any, dst: Any, *args: Any, **kwargs: Any) -> Any:
        _check(dst, "copy")
        return _suspend_guard(_orig_shutil_copyfile, src, dst, *args, **kwargs)

    def _guarded_copy(src: Any, dst: Any, *args: Any, **kwargs: Any) -> Any:
        _check(dst, "copy")
        return _suspend_guard(_orig_shutil_copy, src, dst, *args, **kwargs)

    def _guarded_copy2(src: Any, dst: Any, *args: Any, **kwargs: Any) -> Any:
        _check(dst, "copy")
        return _suspend_guard(_orig_shutil_copy2, src, dst, *args, **kwargs)

    def _guarded_copytree(src: Any, dst: Any, *args: Any, **kwargs: Any) -> Any:
        _check(dst, "copy")
        return _suspend_guard(_orig_shutil_copytree, src, dst, *args, **kwargs)

    def _guarded_move(src: Any, dst: Any, *args: Any, **kwargs: Any) -> Any:
        _check(src, "move")
        _check(dst, "move")
        return _suspend_guard(_orig_shutil_move, src, dst, *args, **kwargs)

    def _guarded_rmtree(path: Any, *args: Any, **kwargs: Any) -> Any:
        _check(path, "delete")
        return _suspend_guard(_orig_shutil_rmtree, path, *args, **kwargs)

    def _guarded_path_open(self: Path, mode: Any = "r", *args: Any, **kwargs: Any) -> Any:
        if _mutating_mode(mode):
            _check(self, "write")
        return _orig_path_open(self, mode, *args, **kwargs)

    def _guarded_path_write_text(self: Path, *args: Any, **kwargs: Any) -> Any:
        _check(self, "write")
        return _orig_path_write_text(self, *args, **kwargs)

    def _guarded_path_write_bytes(self: Path, *args: Any, **kwargs: Any) -> Any:
        _check(self, "write")
        return _orig_path_write_bytes(self, *args, **kwargs)

    def _guarded_path_touch(self: Path, *args: Any, **kwargs: Any) -> Any:
        _check(self, "write")
        return _orig_path_touch(self, *args, **kwargs)

    def _guarded_path_mkdir(self: Path, *args: Any, **kwargs: Any) -> Any:
        _check(self, "mkdir")
        return _orig_path_mkdir(self, *args, **kwargs)

    def _guarded_path_unlink(self: Path, *args: Any, **kwargs: Any) -> Any:
        _check(self, "delete")
        return _orig_path_unlink(self, *args, **kwargs)

    def _guarded_path_rmdir(self: Path, *args: Any, **kwargs: Any) -> Any:
        _check(self, "delete")
        return _orig_path_rmdir(self, *args, **kwargs)

    def _guarded_path_rename(self: Path, target: Any, *args: Any, **kwargs: Any) -> Any:
        _check(self, "move")
        _check(target, "move")
        return _orig_path_rename(self, target, *args, **kwargs)

    def _guarded_path_replace(self: Path, target: Any, *args: Any, **kwargs: Any) -> Any:
        _check(self, "move")
        _check(target, "move")
        return _orig_path_replace(self, target, *args, **kwargs)

    builtins.open = _guarded_open
    io.open = _guarded_io_open
    os.remove = _guarded_remove
    os.unlink = _guarded_unlink
    os.rmdir = _guarded_rmdir
    os.mkdir = _guarded_mkdir
    os.makedirs = _guarded_makedirs
    os.rename = _guarded_rename
    os.replace = _guarded_replace
    shutil.copyfile = _guarded_copyfile
    shutil.copy = _guarded_copy
    shutil.copy2 = _guarded_copy2
    shutil.copytree = _guarded_copytree
    shutil.move = _guarded_move
    shutil.rmtree = _guarded_rmtree
    Path.open = _guarded_path_open
    Path.write_text = _guarded_path_write_text
    Path.write_bytes = _guarded_path_write_bytes
    Path.touch = _guarded_path_touch
    Path.mkdir = _guarded_path_mkdir
    Path.unlink = _guarded_path_unlink
    Path.rmdir = _guarded_path_rmdir
    Path.rename = _guarded_path_rename
    Path.replace = _guarded_path_replace
