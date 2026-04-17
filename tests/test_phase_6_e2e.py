import pytest
from fastapi.testclient import TestClient
from modules.orchestration.api.api import app, run_engine, run_scheduler, workflow_store
from shared.schemas.run import RunState
import time

@pytest.fixture(autouse=True)
def setup_teardown():
    # Clean up runs and jobs before test
    run_engine.store._init_db()
    with run_engine.store._connect() as conn:
        conn.execute("delete from runs")
        conn.execute("delete from run_events")
        conn.execute("delete from run_checkpoints")
    with workflow_store._connect() as conn:
        conn.execute("delete from background_jobs")
        conn.execute("delete from second_level_skill_assets")
        conn.execute("delete from market_items")
    yield

def test_p6_e2e_full_lifecycle():
    client = TestClient(app)
    
    # 1. User inputs a goal via API to create and execute a Run
    res = client.post("/workflow/submit", json={"request": "E2E Test Goal"})
    assert res.status_code == 200
    run_id = res.json()["run_id"]
    
    # Simulate execution completion
    run = run_engine.get_run(run_id)
    run.status = RunState.completed
    run.result_summary = {"status": "success", "data": "e2e validation"}
    run_engine.store.update_run(run)
    
    # 2. Save as Second Level Skill
    res = client.post("/assets/second_level_skill", json={
        "run_id": run_id,
        "name": "E2E Skill",
        "description": "Test skill",
        "category": "test",
        "tags": []
    })
    assert res.status_code == 200
    asset_id = res.json()["asset_id"]
    sls_id = res.json()["second_level_skill_id"]
    
    # 3. Publish to market
    res = client.post("/market/publish", json={
        "asset_id": asset_id,
        "item_type": "second_level_skill",
        "name": "E2E Market Skill",
        "description": "Published skill",
        "category": "test",
        "tags": []
    })
    assert res.status_code == 200
    market_id = res.json()["asset_id"]
    
    # 4. Install to personal space (simulate another user or reinstall)
    # We delete the original asset to simulate fresh install
    workflow_store.delete_second_level_skill_asset(asset_id, "default_user")
    
    res = client.post("/market/install", json={"market_id": market_id})
    assert res.status_code == 200
    new_asset_id = res.json()["asset_id"]
    
    # Retrieve the installed asset to get the template_id
    res = client.get(f"/assets/second_level_skill/{new_asset_id}")
    assert res.status_code == 200
    template_id = res.json()["data"]["second_level_skill_id"]
    assert template_id == sls_id
    
    # 5. Create Background Job
    res = client.post("/jobs", json={
        "template_id": template_id,
        "name": "E2E Background Job",
        "schedule_type": "interval",
        "schedule_config_json": {"interval_seconds": 1}
    })
    assert res.status_code == 200
    job_id = res.json()["job_id"]
    
    # 6. Generate Run / Audit records via Scheduler
    run_scheduler._check_and_trigger_jobs()
    
    # Check if a new run was generated
    runs = run_engine.store.get_runs_by_job_id(job_id)
    assert len(runs) == 1
    new_run_id = runs[0].run_id
    
    # Check Run detail trajectory
    res = client.get(f"/runs/{new_run_id}/detail")
    assert res.status_code == 200
    detail = res.json()
    assert detail["run"]["source_job_id"] == job_id
    assert detail["run"]["second_level_skill_id"] == template_id
    assert detail["run"]["status"] == "running" # It was advanced by scheduler
    
    # Check Job detail
    res = client.get(f"/jobs/{job_id}/detail")
    assert res.status_code == 200
    job_detail = res.json()
    assert job_detail["job"]["job_id"] == job_id
    assert len(job_detail["recent_runs"]) == 1
    assert job_detail["recent_runs"][0]["run_id"] == new_run_id
    
    # Test Job Control: Pause
    res = client.post(f"/jobs/{job_id}/pause")
    assert res.status_code == 200
    assert run_engine.get_run(new_run_id).status == RunState.paused
    
    # Test Job Control: Resume
    res = client.post(f"/jobs/{job_id}/resume")
    assert res.status_code == 200
    assert run_engine.get_run(new_run_id).status == RunState.running
    
    # Test Governance
    res = client.get("/settings/system_params")
    assert res.status_code == 200
    assert "version" in res.json()
    
    res = client.get("/settings/export?entity=runs")
    assert res.status_code == 200
    # Includes the initial api_submit run and the scheduled run
    assert len(res.json()["exported_data"]) == 2
