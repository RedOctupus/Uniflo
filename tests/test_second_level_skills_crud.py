"""Second-level skill CRUD (workspace skills/second_level)."""

from __future__ import annotations

from pathlib import Path

import pytest

from uniflo.runs.second_level_skills import SecondLevelSkillService, _MISSING
from uniflo.runs.service import RunStore


def test_create_manual_update_delete(tmp_path: Path) -> None:
    root = tmp_path / "skills" / "second_level"
    store = RunStore(tmp_path / "runs" / "runs.json")
    svc = SecondLevelSkillService(root=root, run_store=store)
    meta = svc.create_manual(name="  Demo  ", description="Hello", content=None)
    sid = meta["id"]
    assert sid.startswith("sls_")
    assert meta["name"] == "Demo"

    rows = svc.list()
    assert len(rows) == 1

    got = svc.get(sid)
    assert got is not None
    assert "Demo" in got["content"]

    svc.update(sid, name="Renamed", description=_MISSING, content=_MISSING)
    got2 = svc.get(sid)
    assert got2 is not None
    assert got2["metadata"]["name"] == "Renamed"

    svc.update(sid, name=_MISSING, description=_MISSING, content="# Renamed\n\nBody.\n")
    got3 = svc.get(sid)
    assert got3 is not None
    assert "Body." in got3["content"]

    svc.delete(sid)
    assert svc.get(sid) is None


def test_invalid_id_get_returns_none(tmp_path: Path) -> None:
    root = tmp_path / "skills" / "second_level"
    store = RunStore(tmp_path / "runs2" / "runs.json")
    svc = SecondLevelSkillService(root=root, run_store=store)
    assert svc.get("../etc/passwd") is None


def test_update_requires_field(tmp_path: Path) -> None:
    root = tmp_path / "skills" / "second_level"
    store = RunStore(tmp_path / "runs3" / "runs.json")
    svc = SecondLevelSkillService(root=root, run_store=store)
    m = svc.create_manual(name="A", description="B")
    sid = m["id"]
    with pytest.raises(ValueError):
        svc.update(sid)
