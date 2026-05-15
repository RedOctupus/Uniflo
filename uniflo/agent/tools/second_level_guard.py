"""Gate writes under ``skills/second_level`` until ``workflow`` render grants a path."""

from __future__ import annotations

from pathlib import Path

from uniflo.session.manager import Session

_META_KEY = "_uniflo_sl_write_paths"


def rel_workspace_posix(workspace: Path, fp: Path) -> str | None:
    """Return ``workspace``-relative posix path, or None if *fp* is outside."""
    try:
        ws = workspace.resolve()
        rel = fp.resolve().relative_to(ws)
        return rel.as_posix()
    except (ValueError, OSError):
        return None


def is_second_level_workspace_path(workspace: Path, fp: Path) -> bool:
    rel = rel_workspace_posix(workspace, fp)
    return rel is not None and rel.startswith("skills/second_level/")


def grant_second_level_write_path(session: Session, workspace: Path, absolute_path_str: str) -> None:
    """Record one allowed relative path after ``workflow`` render_second_level_skill."""
    raw = (absolute_path_str or "").strip()
    if not raw:
        return
    p = Path(raw).expanduser()
    if not p.is_absolute():
        p = (workspace / p).resolve()
    else:
        p = p.resolve()
    rel = rel_workspace_posix(workspace, p)
    if rel is None or not rel.startswith("skills/second_level/"):
        return
    lst = session.metadata.get(_META_KEY)
    if not isinstance(lst, list):
        lst = []
        session.metadata[_META_KEY] = lst
    if rel not in lst:
        lst.append(rel)


def _pending_paths(session: Session) -> list[str]:
    raw = session.metadata.get(_META_KEY)
    if not isinstance(raw, list):
        return []
    return [str(x) for x in raw if isinstance(x, str) and x.strip()]


def check_second_level_write_allowed(
    *,
    guard: bool,
    workspace: Path,
    session: Session | None,
    resolved_fp: Path,
) -> str | None:
    """If write must be blocked, return an error message; otherwise None."""
    if not guard:
        return None
    if not is_second_level_workspace_path(workspace, resolved_fp):
        return None
    if session is None:
        return (
            "Error: writes under skills/second_level/ are blocked (guard_second_level_writes is on). "
            "Use workflow action render_second_level_skill in the main chat session, then write_file to the "
            "returned path in the same session."
        )
    rel = rel_workspace_posix(workspace, resolved_fp)
    if rel is None:
        return "Error: could not resolve path relative to workspace."
    pending = _pending_paths(session)
    if rel not in pending:
        return (
            f"Error: write to {rel} is not allowed until workflow.render_second_level_skill "
            "returns this path in the same session (second-level write guard)."
        )
    return None


def consume_second_level_write_permission(session: Session, workspace: Path, resolved_fp: Path) -> None:
    """Remove one matching pending path after a successful write (single-use token)."""
    rel = rel_workspace_posix(workspace, resolved_fp)
    if rel is None:
        return
    lst = session.metadata.get(_META_KEY)
    if not isinstance(lst, list):
        return
    try:
        idx = next(i for i, x in enumerate(lst) if isinstance(x, str) and x == rel)
    except StopIteration:
        return
    lst.pop(idx)
    if not lst:
        session.metadata.pop(_META_KEY, None)
    else:
        session.metadata[_META_KEY] = lst
