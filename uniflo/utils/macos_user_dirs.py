"""Resolve macOS user folders to match Finder (e.g. iCloud Desktop vs ~/Desktop)."""

from __future__ import annotations

import errno
import os
import platform
import subprocess
from pathlib import Path


def _finder_desktop_via_osascript() -> Path | None:
    if platform.system() != "Darwin":
        return None
    try:
        proc = subprocess.run(
            ["osascript", "-e", "POSIX path of (path to desktop folder)"],
            capture_output=True,
            text=True,
            timeout=12,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    line = (proc.stdout or "").strip()
    if proc.returncode != 0 or not line:
        return None
    try:
        return Path(line).expanduser().resolve(strict=False)
    except OSError:
        return None


def user_desktop_dir() -> Path:
    """Directory that Finder shows as Desktop.

    On macOS this may differ from ``~/Desktop`` when Desktop & Documents use iCloud
    or other redirection. Elsewhere this is ``~/Desktop``.
    """
    override = os.environ.get("UNIFLO_USER_DESKTOP", "").strip()
    if override:
        return Path(override).expanduser().resolve(strict=False)
    if platform.system() == "Darwin":
        finder = _finder_desktop_via_osascript()
        if finder is not None:
            return finder
    return Path.home().joinpath("Desktop").resolve(strict=False)


def remap_path_if_under_naive_desktop(path: Path) -> Path:
    """If *path* is under ``~/Desktop``, re-base it onto :func:`user_desktop_dir` when they differ."""
    if platform.system() != "Darwin":
        return path
    naive_root = (Path.home() / "Desktop").resolve(strict=False)
    finder_root = user_desktop_dir()
    if naive_root == finder_root:
        return path
    try:
        pr = path.resolve(strict=False)
        rel = pr.relative_to(naive_root)
        return (finder_root / rel).resolve(strict=False)
    except ValueError:
        return path


def filesystem_access_denied_hint(exc: BaseException) -> str:
    """Extra help text when macOS TCC blocks Desktop/Documents (Operation not permitted)."""
    if platform.system() != "Darwin":
        return ""
    msg = str(exc).lower()
    err = getattr(exc, "errno", None)
    if err not in (errno.EPERM, errno.EACCES) and "operation not permitted" not in msg:
        return ""
    return (
        "\n\nmacOS privacy (TCC) blocked access. Open System Settings → Privacy & Security → "
        "Files and Folders, and turn on “Desktop Folder” for the app that launches Uniflo "
        "(Terminal, iTerm2, Cursor, etc.). If Desktop is not listed, add that app under "
        "Full Disk Access. For `uv run`, also try adding the Python binary from `which python3`."
    )
