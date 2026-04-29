"""Path helpers for local P1 runtime data."""

from __future__ import annotations

from pathlib import Path

from uniflo.config.paths import get_workspace_path


def _ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_workspace_runtime_dir() -> Path:
    """Return the local runtime data root for runs and traces."""
    return _ensure_dir(get_workspace_path())


def get_workspace_skills_dir() -> Path:
    """Return the workspace-level Skill asset directory."""
    return _ensure_dir(get_workspace_runtime_dir() / "skills")


def get_runs_path() -> Path:
    """Return the JSON file used for persisted RunRecords."""
    return _ensure_dir(get_workspace_runtime_dir() / "runs") / "runs.json"


def get_trace_path() -> Path:
    """Return the JSONL file used for persisted TraceEvents."""
    return _ensure_dir(get_workspace_runtime_dir() / "trace") / "events.jsonl"


def get_second_level_skills_dir() -> Path:
    """Return the workspace-level second-level Skill asset directory."""
    return _ensure_dir(get_workspace_skills_dir() / "second_level")
