"""Tests for second-level write guard helpers."""

from __future__ import annotations

from pathlib import Path

from uniflo.agent.tools.second_level_guard import (
    check_second_level_write_allowed,
    consume_second_level_write_permission,
    grant_second_level_write_path,
    rel_workspace_posix,
)
from uniflo.session.manager import Session
from uniflo.dbms.login_rate_limit import LoginRateLimiter


def test_login_rate_limiter_window() -> None:
    lim = LoginRateLimiter(3, window_s=60.0)
    assert lim.allow("k1")
    assert lim.allow("k1")
    assert lim.allow("k1")
    assert not lim.allow("k1")


def test_grant_and_consume_roundtrip(tmp_path: Path) -> None:
    ws = tmp_path / "w"
    (ws / "skills" / "second_level" / "my-app").mkdir(parents=True)
    skill = ws / "skills" / "second_level" / "my-app" / "SKILL.md"
    sess = Session(key="api:test")

    grant_second_level_write_path(sess, ws, str(skill))
    rel = rel_workspace_posix(ws, skill.resolve())
    assert rel is not None
    assert rel in sess.metadata["_uniflo_sl_write_paths"]

    assert (
        check_second_level_write_allowed(guard=True, workspace=ws, session=sess, resolved_fp=skill.resolve())
        is None
    )
    consume_second_level_write_permission(sess, ws, skill.resolve())
    assert sess.metadata.get("_uniflo_sl_write_paths") in (None, [])
