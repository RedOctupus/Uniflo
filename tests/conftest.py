"""Pytest 插件：默认关闭需外网的 ClawHub 实时列表，保证单测稳定。"""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _disable_clawhub_live_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNIFLO_CLAWHUB_LIVE", "0")
