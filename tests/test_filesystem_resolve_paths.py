"""Tests for workspace vs user-home path resolution in filesystem tools."""

from __future__ import annotations

import platform
from pathlib import Path

import pytest

from uniflo.agent.tools.filesystem import _resolve_path, user_home_extra_read_dirs


@pytest.fixture(autouse=True)
def _disable_finder_desktop_queries(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests use $HOME/Desktop fixtures; skip real Finder/osascript (would mismatch)."""
    from uniflo.utils import macos_user_dirs as mud

    monkeypatch.setattr(mud, "_finder_desktop_via_osascript", lambda: None)


def test_desktop_segment_resolves_under_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    target = fake_home / "Desktop" / "demo"
    target.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(fake_home))

    ws = tmp_path / "ws"
    ws.mkdir()

    resolved = _resolve_path("Desktop/demo", workspace=ws, allowed_dir=None)
    assert resolved == target.resolve()


def test_bare_name_uses_desktop_when_absent_from_workspace(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    target = fake_home / "Desktop" / "uniflo_test_demo"
    target.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(fake_home))

    ws = tmp_path / "ws"
    ws.mkdir()

    resolved = _resolve_path("uniflo_test_demo", workspace=ws, allowed_dir=None)
    assert resolved == target.resolve()


def test_workspace_wins_when_path_exists_in_both(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    (fake_home / "Desktop" / "x").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(fake_home))

    ws = tmp_path / "ws"
    ws.mkdir()
    ws_target = ws / "uniflo_test_demo"
    ws_target.mkdir()

    resolved = _resolve_path("uniflo_test_demo", workspace=ws, allowed_dir=None)
    assert resolved == ws_target.resolve()


@pytest.mark.skipif(platform.system() != "Darwin", reason="Re-basing ~/Desktop onto Finder path is macOS-only")
def test_remaps_absolute_under_home_desktop_when_finder_differs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    naive_desktop = fake_home / "Desktop"
    naive_desktop.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))

    finder_desktop = tmp_path / "finder_desktop"
    finder_desktop.mkdir()
    target = finder_desktop / "uniflo_test_demo"
    target.mkdir()

    from uniflo.utils import macos_user_dirs as mud

    monkeypatch.setattr(mud, "_finder_desktop_via_osascript", lambda: finder_desktop)

    ws = tmp_path / "ws"
    ws.mkdir()
    resolved = _resolve_path(str(naive_desktop / "uniflo_test_demo"), workspace=ws, allowed_dir=None)
    assert resolved == target.resolve()


def test_user_home_extra_read_dirs_respects_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    fake_home = tmp_path / "h"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    roots = user_home_extra_read_dirs()
    assert (fake_home / "Desktop").resolve() in roots
    assert (fake_home / "Documents").resolve() in roots
