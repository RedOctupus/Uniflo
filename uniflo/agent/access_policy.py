"""Runtime access policy for agent tools.

This module centralizes path and shell access decisions so individual tools do
not each invent their own workspace-boundary semantics.
"""

from __future__ import annotations

import fnmatch
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Literal

from uniflo.config.paths import get_media_dir

AccessOperation = Literal[
    "read",
    "search",
    "write",
    "edit",
    "stat",
    "mkdir",
    "copy",
    "move",
    "delete",
    "exec",
    "library_import",
]
AccessScope = Literal["workspace", "browser_roots", "full"]

_READ_OPS = frozenset({"read", "search", "stat"})
_WRITE_OPS = frozenset({"write", "edit"})
_MANAGE_OPS = frozenset({"mkdir", "copy", "move", "delete"})
_SECRET_NAMES = frozenset(
    {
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
)
_SECRET_SUFFIXES = (".pem", ".key", ".p12", ".pfx")
_SECRET_GLOBS = ("*.env", ".env.*", "*token*", "*secret*")
_WORKSPACE_INTERNAL_NAMES = frozenset(
    {".uniflo", "runs", "sessions", "trace"}
)


@dataclass(frozen=True, slots=True)
class AccessDecision:
    allowed: bool
    operation: str
    path: str
    reason: str
    matched_rule: str
    requestable: bool = False

    def error_message(self) -> str:
        return (
            f"Access denied for {self.operation} on {self.path}: "
            f"{self.reason}; outside allowed directory (rule: {self.matched_rule})"
        )


@dataclass(frozen=True, slots=True)
class ToolAccessPolicy:
    workspace: Path
    filesystem_mode: AccessScope = "workspace"
    write_scope: AccessScope = "workspace"
    manage_scope: AccessScope = "workspace"
    exec_scope: Literal["workspace", "full"] = "workspace"
    read_roots: tuple[Path, ...] = ()
    search_roots: tuple[Path, ...] = ()
    write_roots: tuple[Path, ...] = ()
    manage_roots: tuple[Path, ...] = ()
    exec_roots: tuple[Path, ...] = ()
    browser_roots: tuple[Path, ...] = ()
    library_root: Path | None = None
    media_root: Path | None = None
    builtin_skills_root: Path | None = None
    scoped_root: Path | None = None

    @classmethod
    def build(
        cls,
        *,
        workspace: Path,
        config: Any = None,
        browser_roots: list[Path] | tuple[Path, ...] | None = None,
        library_root: Path | None = None,
        builtin_skills_root: Path | None = None,
    ) -> "ToolAccessPolicy":
        workspace = workspace.expanduser().resolve()
        media_root = get_media_dir().resolve()
        fs_mode = _scope_value(getattr(config, "filesystem_mode", "workspace"))
        write_scope = _scope_value(getattr(config, "write_scope", "workspace"))
        manage_scope = _scope_value(getattr(config, "manage_scope", "workspace"))
        exec_scope = str(getattr(config, "exec_scope", "workspace") or "workspace")
        if exec_scope not in {"workspace", "full"}:
            exec_scope = "workspace"

        browser_roots_resolved = [
            root.expanduser().resolve()
            for root in (browser_roots or ())
        ]
        read_roots = [workspace, media_root]
        search_roots = [workspace, media_root]
        if builtin_skills_root is not None:
            builtin = builtin_skills_root.expanduser().resolve()
            read_roots.append(builtin)
            search_roots.append(builtin)
        if fs_mode == "browser_roots":
            read_roots.extend(browser_roots_resolved)
            search_roots.extend(browser_roots_resolved)

        write_roots = [workspace]
        if write_scope == "browser_roots":
            write_roots.extend(browser_roots_resolved)

        manage_roots = [workspace]
        if manage_scope == "browser_roots":
            manage_roots.extend(browser_roots_resolved)

        return cls(
            workspace=workspace,
            filesystem_mode=fs_mode,
            write_scope=write_scope,
            manage_scope=manage_scope,
            exec_scope=exec_scope,  # type: ignore[arg-type]
            read_roots=tuple(_unique_paths(read_roots)),
            search_roots=tuple(_unique_paths(search_roots)),
            write_roots=tuple(_unique_paths(write_roots)),
            manage_roots=tuple(_unique_paths(manage_roots)),
            exec_roots=(workspace,),
            browser_roots=tuple(_unique_paths(browser_roots_resolved)),
            library_root=library_root.expanduser().resolve() if library_root else None,
            media_root=media_root,
            builtin_skills_root=builtin_skills_root.expanduser().resolve() if builtin_skills_root else None,
        )

    def with_read_search_roots(self, roots: list[Path] | tuple[Path, ...]) -> "ToolAccessPolicy":
        resolved = [p.expanduser().resolve() for p in roots]
        return replace(
            self,
            read_roots=tuple(_unique_paths([*self.read_roots, *resolved])),
            search_roots=tuple(_unique_paths([*self.search_roots, *resolved])),
            scoped_root=resolved[0] if resolved else self.scoped_root,
        )

    def scoped_read_search_only(self, root: Path) -> "ToolAccessPolicy":
        resolved = root.expanduser().resolve()
        return replace(
            self,
            read_roots=(resolved,),
            search_roots=(resolved,),
            scoped_root=resolved,
        )

    def check_path(self, operation: AccessOperation | str, path: str | Path) -> AccessDecision:
        op = str(operation)
        resolved = Path(path).expanduser().resolve(strict=False)
        display = str(resolved)

        deny = self._deny_first(op, resolved)
        if deny is not None:
            return deny

        if self._is_under_optional(resolved, self.library_root):
            return AccessDecision(
                False,
                op,
                display,
                "library files must be accessed through library tools",
                "deny.library.direct_tool_access",
                False,
            )

        if self._is_under_optional(resolved, self.builtin_skills_root):
            if op in _READ_OPS:
                return _allow(op, display, "allow.builtin_skills.read")
            return _deny(op, display, "builtin skills are read-only", "deny.builtin_skills.write", False)

        if self._is_under_optional(resolved, self.media_root):
            if op in _READ_OPS:
                return _allow(op, display, "allow.media.read")
            return _deny(op, display, "media files are read-only", "deny.media.write", False)

        if self._is_workspace_internal(resolved) and (op in _WRITE_OPS or op in _MANAGE_OPS):
            return _deny(
                op,
                display,
                "workspace runtime state is not writable through ordinary file tools",
                "deny.workspace_internal.write",
                False,
            )

        if op in _READ_OPS:
            return self._check_roots(op, resolved, self._effective_read_roots(op), "read/search")

        if op in _WRITE_OPS:
            return self._check_write_or_manage(op, resolved, self.write_scope, self.write_roots, "write/edit")

        if op in _MANAGE_OPS:
            return self._check_write_or_manage(op, resolved, self.manage_scope, self.manage_roots, "manage")

        if op == "library_import":
            return self._check_roots(op, resolved, self._effective_read_roots("read"), "library import source")

        return _deny(op, display, f"unknown access operation '{op}'", "deny.unknown_operation", False)

    def check_exec(self, command: str, working_dir: str | Path) -> AccessDecision:
        resolved = Path(working_dir).expanduser().resolve(strict=False)
        display = str(resolved)
        deny = self._deny_first("exec", resolved)
        if deny is not None:
            return deny
        if self.exec_scope == "full":
            return _allow("exec", display, "allow.exec.full")
        if any(_is_under(resolved, root) for root in self.exec_roots):
            return _allow("exec", display, "allow.exec.workspace")
        return _deny(
            "exec",
            display,
            "exec is restricted to the workspace unless explicitly configured",
            "deny.exec.outside_workspace",
            True,
        )

    def describe(self) -> dict[str, Any]:
        def paths(items: tuple[Path, ...]) -> list[str]:
            return [str(p) for p in items]

        return {
            "filesystem_mode": self.filesystem_mode,
            "write_scope": self.write_scope,
            "manage_scope": self.manage_scope,
            "exec_scope": self.exec_scope,
            "read_roots": paths(self.read_roots),
            "search_roots": paths(self.search_roots),
            "write_roots": paths(self.write_roots),
            "manage_roots": paths(self.manage_roots),
            "exec_roots": paths(self.exec_roots),
            "browser_roots": paths(self.browser_roots),
            "scoped_root": str(self.scoped_root) if self.scoped_root else None,
            "deny": {
                "secrets": True,
                "system_paths": True,
                "workspace_internal_write": True,
                "library_direct_file_tools": True,
            },
        }

    def _check_roots(
        self,
        op: str,
        path: Path,
        roots: tuple[Path, ...],
        label: str,
    ) -> AccessDecision:
        display = str(path)
        if self.filesystem_mode == "full":
            return _allow(op, display, f"allow.full.{op}")
        if any(_is_under(path, root) for root in roots):
            return _allow(op, display, f"allow.{label}.roots")
        return _deny(
            op,
            display,
            f"{label} is outside the current allowed roots",
            f"deny.{label}.outside_roots",
            True,
        )

    def _check_write_or_manage(
        self,
        op: str,
        path: Path,
        scope: AccessScope,
        roots: tuple[Path, ...],
        label: str,
    ) -> AccessDecision:
        display = str(path)
        if scope == "full":
            return _allow(op, display, f"allow.{label}.full")
        if any(_is_under(path, root) for root in roots):
            return _allow(op, display, f"allow.{label}.workspace")
        return _deny(
            op,
            display,
            f"{label} is restricted to the workspace by default",
            f"deny.{label}.outside_workspace",
            True,
        )

    def _effective_read_roots(self, op: str) -> tuple[Path, ...]:
        return self.search_roots if op == "search" else self.read_roots

    def _deny_first(self, op: str, path: Path) -> AccessDecision | None:
        display = str(path)
        if _is_secret_path(path):
            return _deny(op, display, "secret-looking files are blocked", "deny.secret", False)
        if _is_system_path(path):
            return _deny(op, display, "system paths are blocked", "deny.system_path", False)
        return None

    def _is_workspace_internal(self, path: Path) -> bool:
        if not _is_under(path, self.workspace):
            return False
        try:
            rel = path.relative_to(self.workspace)
        except ValueError:
            return False
        return bool(rel.parts and rel.parts[0] in _WORKSPACE_INTERNAL_NAMES)

    @staticmethod
    def _is_under_optional(path: Path, root: Path | None) -> bool:
        return bool(root and _is_under(path, root))


def _scope_value(value: Any) -> AccessScope:
    raw = str(value or "workspace").strip().lower()
    if raw in {"workspace", "browser_roots", "full"}:
        return raw  # type: ignore[return-value]
    return "workspace"


def _allow(op: str, path: str, rule: str) -> AccessDecision:
    return AccessDecision(True, op, path, "allowed", rule, False)


def _deny(op: str, path: str, reason: str, rule: str, requestable: bool) -> AccessDecision:
    return AccessDecision(False, op, path, reason, rule, requestable)


def _unique_paths(paths: list[Path]) -> list[Path]:
    out: list[Path] = []
    seen: set[str] = set()
    for path in paths:
        key = str(path)
        if key not in seen:
            seen.add(key)
            out.append(path)
    return out


def _is_under(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root.resolve())
        return True
    except ValueError:
        return False


def _is_secret_path(path: Path) -> bool:
    name = path.name.lower()
    if name in _SECRET_NAMES:
        return True
    if name.endswith(_SECRET_SUFFIXES):
        return True
    return any(fnmatch.fnmatch(name, pattern) for pattern in _SECRET_GLOBS)


def _is_system_path(path: Path) -> bool:
    try:
        resolved = path.resolve(strict=False)
    except OSError:
        resolved = path
    if sys.platform == "win32":
        s = str(resolved).replace("\\", "/").lower()
        prefixes = (
            "c:/windows",
            "c:/program files",
            "c:/program files (x86)",
            "c:/programdata",
        )
        return any(s == p or s.startswith(p + "/") for p in prefixes)
    posix = resolved.as_posix()
    prefixes = (
        "/etc",
        "/proc",
        "/sys",
        "/dev",
        "/boot",
        "/bin",
        "/sbin",
        "/lib",
        "/lib64",
        "/usr/lib",
        "/usr/local/lib",
        "/var/log",
        "/private/etc",
        "/private/var/log",
        "/System",
    )
    return any(posix == p or posix.startswith(p + "/") for p in prefixes)
