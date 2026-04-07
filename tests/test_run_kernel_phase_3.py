import uuid
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from modules.audit_trace.store.workflow_store import workflow_store
from modules.orchestration.api.api import app, run_engine
from shared.schemas.assets import SecondLevelSkillAsset, SecondLevelSkillTemplate
from shared.schemas.run import RunStage, RunState

client = TestClient(app)


def test_p3_second_level_skill_schema():
    # P3-A: Schema check
    tpl = SecondLevelSkillTemplate(
        second_level_skill_id="sls_test_1",
        name="Test App",
        description="A test app",
        category="default",
        source_run_id="run_123",
    )
    assert tpl.second_level_skill_id == "sls_test_1"
    assert tpl.source_run_id == "run_123"

    asset = SecondLevelSkillAsset(
        asset_id="ast_test_1",
        second_level_skill_id="sls_test_1",
        user_id="user_1",
        display_name="Test App Asset",
    )
    assert asset.asset_id == "ast_test_1"
    assert asset.second_level_skill_id == "sls_test_1"


def test_p3_store_operations():
    # P3-B: Store check
    tpl_id = f"sls_store_test_{uuid.uuid4().hex}"
    ast_id = f"ast_store_test_{uuid.uuid4().hex}"

    tpl = SecondLevelSkillTemplate(
        second_level_skill_id=tpl_id,
        name="Store Test App",
        description="A store test app",
        category="default",
        source_run_id="run_456",
    )
    workflow_store.save_second_level_skill_template(tpl)

    asset = SecondLevelSkillAsset(
        asset_id=ast_id,
        second_level_skill_id=tpl_id,
        user_id="user_test",
        display_name="My Store Test App",
    )
    workflow_store.save_second_level_skill_asset(asset)

    assets = workflow_store.get_second_level_skill_assets("user_test")
    assert len(assets) >= 1

    fetched_asset = workflow_store.get_second_level_skill_asset(ast_id, "user_test")
    assert fetched_asset is not None
    assert fetched_asset.display_name == "My Store Test App"

    fetched_tpl = workflow_store.get_second_level_skill_template(tpl_id)
    assert fetched_tpl is not None
    assert fetched_tpl.source_run_id == "run_456"

    workflow_store.update_second_level_skill_asset_name(
        ast_id, "user_test", "Updated Name"
    )
    updated_asset = workflow_store.get_second_level_skill_asset(ast_id, "user_test")
    assert updated_asset.display_name == "Updated Name"

    workflow_store.delete_second_level_skill_asset(ast_id, "user_test")
    assert workflow_store.get_second_level_skill_asset(ast_id, "user_test") is None


def test_p3_api_save_and_manage():
    # Mock an incomplete run first
    incomplete_run = run_engine.create_run(
        entry_type="test", goal="Test incomplete goal"
    )
    incomplete_run.status = RunState.running
    run_engine.store.update_run(incomplete_run)

    # Test constraint: Only completed runs can be saved
    resp = client.post(
        "/assets/second_level_skill",
        json={
            "run_id": incomplete_run.run_id,
            "name": "API Incomplete App",
            "description": "Should fail",
            "category": "default",
            "tags": ["test"],
        },
    )
    assert resp.status_code == 400
    assert "Only completed runs can be saved" in resp.json()["detail"]

    # Mock a completed run
    run = run_engine.create_run(entry_type="test", goal="Test goal")
    run.status = RunState.completed
    run.stage = RunStage.done
    run.result_summary = {"answer": "success"}
    run_engine.store.update_run(run)

    # P3-C: Save via API
    resp = client.post(
        "/assets/second_level_skill",
        json={
            "run_id": run.run_id,
            "name": "API Test App",
            "description": "API Test Description",
            "category": "default",
            "tags": ["test"],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    asset_id = data["asset_id"]
    template_id = data["second_level_skill_id"]

    # P3-D: My Apps APIs
    # List
    resp = client.get("/assets/second_level_skill")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert any(item["asset_id"] == asset_id for item in items)

    # Detail
    resp = client.get(f"/assets/second_level_skill/{asset_id}")
    assert resp.status_code == 200
    detail = resp.json()
    assert detail["data"]["asset_id"] == asset_id
    assert detail["data"]["second_level_skill_id"] == template_id
    assert detail["data"]["source_run_id"] == run.run_id

    # Edit
    resp = client.put(
        f"/assets/second_level_skill/{asset_id}",
        json={"display_name": "API Updated Name"},
    )
    assert resp.status_code == 200

    resp = client.get(f"/assets/second_level_skill/{asset_id}")
    assert resp.json()["data"]["display_name"] == "API Updated Name"

    # Delete
    resp = client.delete(f"/assets/second_level_skill/{asset_id}")
    assert resp.status_code == 200

    resp = client.get(f"/assets/second_level_skill/{asset_id}")
    assert resp.status_code == 404
