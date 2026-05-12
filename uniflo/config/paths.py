"""Runtime path helpers derived from the active config context."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from uniflo.config.loader import get_config_path
from uniflo.utils.helpers import ensure_dir


def get_data_dir() -> Path:
    """Return the instance-level runtime data directory."""
    return ensure_dir(get_config_path().parent)


def get_runtime_subdir(name: str) -> Path:
    """Return a named runtime subdirectory under the instance data dir."""
    return ensure_dir(get_data_dir() / name)


def get_media_dir(channel: str | None = None) -> Path:
    """Return the media directory, optionally namespaced per channel."""
    base = get_runtime_subdir("media")
    return ensure_dir(base / channel) if channel else base


def get_library_dir() -> Path:
    """Return the shared user-level long-term library directory.

    Previous builds stored this data under ``~/.uniflo/assets/library``.
    Migrate once when the new directory does not yet exist.
    """
    root = Path.home() / ".uniflo"
    current = root / "library"
    legacy = root / "assets" / "library"
    if not current.exists() and legacy.exists():
        ensure_dir(current.parent)
        shutil.move(str(legacy), str(current))
    return ensure_dir(current)


def get_library_snapshot_dir() -> Path:
    """Return the library snapshot directory."""
    return ensure_dir(get_library_dir() / "snapshots")


def get_desktop_organize_dir() -> Path:
    """Return the user-level desktop organize state directory."""
    return ensure_dir(Path.home() / ".uniflo" / "desktop_organize")


def get_desktop_dir() -> Path | None:
    """Return the current user's desktop directory when it can be resolved."""
    if sys.platform == "win32":
        desktop = _get_windows_desktop_dir()
        if desktop is not None:
            return desktop
    desktop = Path.home() / "Desktop"
    if desktop.is_dir():
        return desktop.resolve()
    return None


def _get_windows_desktop_dir() -> Path | None:
    """Resolve the Windows Desktop known folder."""
    if sys.platform != "win32":
        return None
    # Prefer the shell-known-folder API over hardcoded ~/Desktop.
    try:
        from ctypes import POINTER, Structure, byref, c_byte, c_ulong, c_ushort, c_wchar_p, pointer, windll
        from ctypes.wintypes import HANDLE
        from uuid import UUID

        class _GuidStruct(Structure):
            _fields_ = [
                ("Data1", c_ulong),
                ("Data2", c_ushort),
                ("Data3", c_ushort),
                ("Data4", c_byte * 8),
            ]

        value = UUID("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}")
        raw = value.bytes_le
        guid = _GuidStruct()
        guid.Data1 = int.from_bytes(raw[0:4], "little")
        guid.Data2 = int.from_bytes(raw[4:6], "little")
        guid.Data3 = int.from_bytes(raw[6:8], "little")
        guid.Data4[:] = raw[8:]

        SHGetKnownFolderPath = windll.shell32.SHGetKnownFolderPath
        SHGetKnownFolderPath.argtypes = [POINTER(_GuidStruct), c_ulong, HANDLE, POINTER(c_wchar_p)]
        SHGetKnownFolderPath.restype = c_ulong
        CoTaskMemFree = windll.ole32.CoTaskMemFree
        CoTaskMemFree.argtypes = [HANDLE]
        CoTaskMemFree.restype = None

        path_ptr = c_wchar_p()
        result = SHGetKnownFolderPath(pointer(guid), 0, None, byref(path_ptr))
        if result == 0 and path_ptr.value:
            try:
                path = Path(path_ptr.value)
                if path.is_dir():
                    return path.resolve()
            finally:
                CoTaskMemFree(path_ptr)
    except Exception:
        pass

    home = Path(os.path.expanduser("~"))
    desktop = home / "Desktop"
    if desktop.is_dir():
        return desktop.resolve()
    return None


def get_cron_dir() -> Path:
    """Return the cron storage directory."""
    return get_runtime_subdir("cron")


def get_logs_dir() -> Path:
    """Return the logs directory."""
    return get_runtime_subdir("logs")


def get_workspace_path(workspace: str | None = None) -> Path:
    """Resolve and ensure the agent workspace path."""
    path = Path(workspace).expanduser() if workspace else Path.home() / ".uniflo" / "workspace"
    return ensure_dir(path)


def is_default_workspace(workspace: str | Path | None) -> bool:
    """Return whether a workspace resolves to uniflo's default workspace path."""
    current = Path(workspace).expanduser() if workspace is not None else Path.home() / ".uniflo" / "workspace"
    default = Path.home() / ".uniflo" / "workspace"
    return current.resolve(strict=False) == default.resolve(strict=False)


def get_cli_history_path() -> Path:
    """Return the shared CLI history file path."""
    return Path.home() / ".uniflo" / "history" / "cli_history"


def get_bridge_install_dir() -> Path:
    """Return the shared WhatsApp bridge installation directory."""
    return Path.home() / ".uniflo" / "bridge"


def get_legacy_sessions_dir() -> Path:
    """Return the legacy global session directory used for migration fallback."""
    return Path.home() / ".uniflo" / "sessions"
