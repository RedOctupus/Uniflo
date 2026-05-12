"""Coarse candidate collection and text previews for workspace semantic search."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from loguru import logger

from uniflo.utils.document import extract_text

# Document-oriented extensions for semantic search coarse filter
_SEMANTIC_ALLOWED_SUFFIXES: frozenset[str] = frozenset(
    {".pdf", ".docx", ".txt", ".md", ".pptx", ".xlsx", ".csv", ".html", ".htm"}
)
_JUNK_NAME_SUFFIXES: tuple[str, ...] = (".log", ".tmp", ".lock")

_MAX_DEFAULT_FILE_BYTES = 50 * 1024 * 1024

_DIR_BLACKLIST_LOWER: frozenset[str] = frozenset(
    name.lower()
    for name in (
        "node_modules",
        ".git",
        ".svn",
        "__pycache__",
        ".venv",
        "venv",
        "env",
        "vendor",
        "target",
        "build",
        "dist",
        ".cache",
        ".npm",
        ".yarn",
        ".cargo",
        "Library",
        "AppData",
        ".Trash",
        "$RECYCLE.BIN",
        "System Volume Information",
        ".Spotlight-V100",
    )
)

_HOME_PRIORITY_SUBDIRS: tuple[str, ...] = (
    "Desktop",
    "Documents",
    "Downloads",
    "学习",
    "笔记",
    "projects",
)

__all__ = (
    "collect_candidates",
    "parse_semantic_exts_query",
    "read_file_preview",
    "read_file_preview_head",
)


def parse_semantic_exts_query(raw: str | None) -> frozenset[str] | None:
    """Parse ``exts=pdf,md`` into ``frozenset({'.pdf', '.md'})`` intersected with defaults; empty → None."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    parts = [p.strip().lstrip(".").lower() for p in raw.split(",") if p.strip()]
    if not parts:
        return None
    wanted = {f".{p}" for p in parts}
    inter = frozenset(wanted & set(_SEMANTIC_ALLOWED_SUFFIXES))
    return inter if inter else None


def _path_matches_query(hay: str, query: str) -> bool:
    qnorm = (query or "").strip().lower()
    if not qnorm:
        return False
    tokens = [t for t in qnorm.split() if len(t) >= 2]
    if tokens:
        return any(t in hay for t in tokens)
    return qnorm in hay


def _name_matches_query(filename: str, query: str) -> bool:
    return _path_matches_query(filename.lower(), query)


def _file_allowed_for_semantic(name: str, suffix_allow: frozenset[str]) -> bool:
    lower = name.lower()
    for junk in _JUNK_NAME_SUFFIXES:
        if lower.endswith(junk):
            return False
    ext = Path(name).suffix.lower()
    return ext in suffix_allow


def _dir_blacklisted(name: str) -> bool:
    return name.lower() in _DIR_BLACKLIST_LOWER


def _initial_scan_stack(root: Path, *, common_dirs_only: bool) -> list[Path]:
    """DFS stack seed: whole *root* or, when *root* is user home and flag set, common subdirs only."""
    root = root.resolve()
    home = Path.home().resolve()
    if common_dirs_only and root == home:
        seeds = [root / sub for sub in _HOME_PRIORITY_SUBDIRS if (root / sub).is_dir()]
        return seeds if seeds else [root]
    return [root]


def collect_candidates(
    root: Path,
    query: str,
    *,
    max_candidates: int = 72,
    include_large: bool = False,
    common_dirs_only: bool = False,
    allowed_suffixes: frozenset[str] | None = None,
) -> tuple[list[dict[str, Any]], int, bool]:
    """Scan *root* with ``os.scandir`` (stack DFS), skip blacklisted dirs, return loose matches.

    Phase 1: OR-token match on **filename** only. If traversal finishes with fewer than
    *max_candidates*, phase 2 rescans from the same roots matching **path + name** for
    files not already collected.

    Returns ``(candidates, files_scanned, truncated)``. *truncated* is True when collection
    stopped early because *max_candidates* was reached before the scan completed.
    """
    root = root.resolve()
    suffix_allow = allowed_suffixes if allowed_suffixes is not None else _SEMANTIC_ALLOWED_SUFFIXES
    max_bytes: int | None = None if include_large else _MAX_DEFAULT_FILE_BYTES

    out: list[dict[str, Any]] = []
    added_rels: set[str] = set()
    scanned = 0
    truncated = False

    def try_append(entry: os.DirEntry[str], rel_posix: str, fn: str, phase: int) -> None:
        nonlocal truncated
        if len(out) >= max_candidates:
            return
        if rel_posix in added_rels:
            return
        if phase == 1:
            if not _name_matches_query(fn, query):
                return
        else:
            hay = f"{rel_posix}/{fn}".lower()
            if not _path_matches_query(hay, query):
                return
        if not _file_allowed_for_semantic(fn, suffix_allow):
            return
        try:
            st = entry.stat(follow_symlinks=False)
        except OSError:
            return
        if max_bytes is not None and st.st_size > max_bytes:
            return
        fp = Path(entry.path)
        out.append(
            {
                "abs_path": str(fp.resolve()),
                "rel_posix": rel_posix,
                "name": fn,
                "size": st.st_size,
                "mtime": int(st.st_mtime),
            }
        )
        added_rels.add(rel_posix)

    def run_phase(phase: int) -> bool:
        """Return True if scan should stop entirely (truncated)."""
        nonlocal scanned, truncated
        stack = list(reversed(_initial_scan_stack(root, common_dirs_only=common_dirs_only)))
        while stack:
            dir_path = stack.pop()
            try:
                with os.scandir(dir_path) as it:
                    child_dirs: list[Path] = []
                    for entry in it:
                        if entry.is_dir(follow_symlinks=False):
                            if _dir_blacklisted(entry.name):
                                continue
                            child_dirs.append(Path(entry.path))
                        elif entry.is_file(follow_symlinks=False):
                            scanned += 1
                            if len(out) >= max_candidates:
                                truncated = True
                                return True
                            fn = entry.name
                            fp = Path(entry.path)
                            try:
                                rel = fp.relative_to(root)
                            except ValueError:
                                continue
                            rel_posix = str(rel).replace("\\", "/")
                            try_append(entry, rel_posix, fn, phase)
                            if len(out) >= max_candidates:
                                truncated = True
                                return True
                    child_dirs.sort(key=lambda p: p.name.lower())
                    for p in reversed(child_dirs):
                        stack.append(p)
            except OSError as exc:
                logger.debug("collect_candidates scandir failed {}: {}", dir_path, exc)
        return False

    if run_phase(1):
        return out, scanned, truncated
    if len(out) < max_candidates and not truncated:
        run_phase(2)
    return out, scanned, truncated


def read_file_preview(path: Path | str, *, max_chars: int = 800) -> str:
    """Return a short plain-text preview using :func:`extract_text`, or empty string."""
    p = Path(path) if not isinstance(path, Path) else path
    if not p.is_file():
        return ""
    try:
        raw = extract_text(p)
    except Exception as exc:
        logger.debug("read_file_preview extract_text failed {}: {}", p, exc)
        return ""
    if raw is None:
        return ""
    text = raw.strip()
    if not text or text.startswith("[error:") or text.startswith("[image:"):
        return ""
    return text[:max_chars]


def read_file_preview_head(path: Path | str, *, max_bytes: int = 512) -> str:
    """Read the first *max_bytes* of a file as text (best-effort); no full-document extract."""
    p = Path(path) if not isinstance(path, Path) else path
    if not p.is_file():
        return ""
    try:
        with p.open("rb") as f:
            blob = f.read(max_bytes)
    except OSError as exc:
        logger.debug("read_file_preview_head open failed {}: {}", p, exc)
        return ""
    if not blob:
        return ""
    try:
        text = blob.decode("utf-8", errors="ignore")
    except Exception:
        text = ""
    if not text.strip():
        try:
            text = blob.decode("latin-1", errors="ignore")
        except Exception:
            return ""
    return text
