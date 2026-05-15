"""Catalog AppItem builder tests."""

from __future__ import annotations

import json
from pathlib import Path

from uniflo.assets.store import AssetStore
from uniflo.assets.types import AssetRecord
from uniflo.catalog.builder import build_catalog, catalog_schema
from uniflo.config.schema import Config, ToolsConfig


def test_catalog_schema_version() -> None:
    s = catalog_schema()
    assert s.get("version") == 1
    assert "app_item_fields" in s
    assert "mcp_server" in s["kinds"]


def test_build_catalog_asset_roundtrip(tmp_path: Path) -> None:
    ws = tmp_path / "w"
    (ws / "assets").mkdir(parents=True)
    store_path = ws / "assets" / "assets.json"
    store = AssetStore(store_path)
    store.create(
        type="application",
        title="Demo App",
        description="d",
        path=str(ws / "skills" / "second_level" / "demo" / "SKILL.md"),
        source_run_id="run_1",
        source_trace_event_id=None,
        metadata={"kind": "workflow_app"},
    )
    cfg = Config(tools=ToolsConfig())
    rows = build_catalog(workspace=ws, asset_store=store, runtime_config=cfg, kinds={"asset_application"})
    assert len(rows) == 1
    assert rows[0]["kind"] == "asset_application"
    assert rows[0]["id"].startswith("asset:")


def test_workflow_app_disk_detection(tmp_path: Path) -> None:
    ws = tmp_path / "w"
    sl = ws / "skills" / "second_level" / "my-trip"
    sl.mkdir(parents=True)
    skill_md = sl / "SKILL.md"
    skill_md.write_text(
        "---\nname: my-trip\ndescription: Trip planner\nmetadata:\n  uniflo:\n    level: 2\n    kind: workflow_app\n---\n\n# Trip\n",
        encoding="utf-8",
    )
    store = AssetStore(ws / "assets" / "assets.json")
    (ws / "assets").mkdir(parents=True)
    rows = build_catalog(workspace=ws, asset_store=store, runtime_config=None, kinds={"workflow_app"})
    ids = {r["id"] for r in rows}
    assert "workflow_app:my-trip" in ids
    wf = next(r for r in rows if r["id"] == "workflow_app:my-trip")
    assert wf["provenance"]["slug"] == "my-trip"


def test_run_skill_metadata(tmp_path: Path) -> None:
    ws = tmp_path / "w"
    sid = "sls_abc123def456"
    d = ws / "skills" / "second_level" / sid
    d.mkdir(parents=True)
    meta = {"id": sid, "name": "From Run", "description": "x", "source_run_id": "r1", "created_at": "2026-01-01T00:00:00Z"}
    (d / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    (d / "SKILL.md").write_text("---\nname: x\ndescription: y\n---\n\n# Hi\n", encoding="utf-8")
    store = AssetStore(ws / "assets" / "assets.json")
    (ws / "assets").mkdir(parents=True)
    rows = build_catalog(workspace=ws, asset_store=store, runtime_config=None, kinds={"second_level_run_skill"})
    assert any(r["id"] == f"sls:{sid}" for r in rows)
