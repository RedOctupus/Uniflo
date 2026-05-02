"""Runtime path helpers derived from the active config context."""

from __future__ import annotations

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


def get_user_assets_dir() -> Path:
    """Return the user-level shared assets directory."""
    return ensure_dir(Path.home() / ".uniflo" / "assets")


def get_assets_library_dir() -> Path:
    """Return the user-level long-term asset library directory."""
    return ensure_dir(get_user_assets_dir() / "library")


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
