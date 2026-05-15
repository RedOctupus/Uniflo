"""Tests for monorepo .env discovery."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from uniflo.config.env_bootstrap import load_uniflo_dotenv


def test_load_dotenv_finds_repo_via_web_package_json(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """从子目录 cwd 启动时仍能加载仓库根 ``.env``。"""
    repo = tmp_path / "repo"
    (repo / "web").mkdir(parents=True)
    (repo / "web" / "package.json").write_text("{}", encoding="utf-8")
    (repo / ".env").write_text("UNIFLO_SKILLMP_API_KEY=from_root_env\n", encoding="utf-8")
    sub = repo / "web"
    sub.mkdir(exist_ok=True)
    monkeypatch.chdir(sub)
    monkeypatch.delenv("UNIFLO_SKILLMP_API_KEY", raising=False)
    load_uniflo_dotenv()
    assert os.environ.get("UNIFLO_SKILLMP_API_KEY") == "from_root_env"
