import sqlite3
import time
from datetime import datetime, timedelta, timezone

import pytest

from modules.audit_trace.store.run_store import RunStore
from modules.audit_trace.store.workflow_store import WorkflowStore
from modules.orchestration.run.engine import RunEngine
from modules.orchestration.run.scheduler import RunScheduler
from shared.schemas.background_jobs import BackgroundJob
from shared.schemas.run import RunState


@pytest.fixture
def run_store(tmp_path):
    return RunStore(db_path=tmp_path / "test_run.db")


@pytest.fixture
def workflow_store(tmp_path):
    return WorkflowStore(db_path=tmp_path / "test_wf.db")


@pytest.fixture
def run_engine(run_store):
    return RunEngine(run_store=run_store)


@pytest.fixture
def scheduler(run_engine, workflow_store):
    return RunScheduler(run_engine, workflow_store)


def test_p5_a_scheduler_creates_run(scheduler, workflow_store, run_store):
    now = datetime.now(timezone.utc).replace(microsecond=0)

    # Create a background job
    job = BackgroundJob(
        job_id="job_1",
        template_id="skill_1",
        user_id="user_1",
        name="test_job",
        schedule_type="interval",
        schedule_config_json={"interval_seconds": 1},
        status="pending",
    )
    workflow_store.save_background_job(job)

    scheduler._check_and_trigger_jobs()

    # Check if run is created
    runs = run_store.list_runs()
    assert len(runs) == 1
    assert runs[0].source_job_id == "job_1"
    assert runs[0].second_level_skill_id == "skill_1"
    # Should not be queued anymore, since we advanced it in scheduler
    assert runs[0].status == RunState.running

    # Check if job next_run_at is updated
    updated_jobs = workflow_store.get_background_jobs("user_1")
    assert len(updated_jobs) == 1
    assert updated_jobs[0].last_run_at is not None
    assert updated_jobs[0].next_run_at is not None


def test_p5_b_checkpoint_creation_and_query(run_engine, run_store):
    # Create a run
    run = run_engine.create_run(entry_type="test")
    run_id = run.run_id

    # Advance to running
    run_engine.advance_run(run_id)

    # Advance to plan_build
    run_engine.advance_run(run_id)

    # Checkpoints should be created
    checkpoints = run_engine.get_run_checkpoints(run_id)
    assert len(checkpoints) == 1
    assert checkpoints[0].run_id == run_id
    assert checkpoints[0].stage == "plan_build"

    time.sleep(1)  # Ensure different created_at

    # Advance to subagent_execute
    run_engine.advance_run(run_id)

    checkpoints = run_engine.get_run_checkpoints(run_id)
    assert len(checkpoints) == 2
    assert checkpoints[0].stage == "subagent_execute"  # It's ordered desc


def test_p5_c_pause_resume_terminate(run_engine, run_store):
    run = run_engine.create_run(entry_type="test")
    run_id = run.run_id

    # Start it
    run_engine.advance_run(run_id)

    # Pause it
    run = run_engine.pause_run(run_id)
    assert run.status == RunState.paused

    # Attempt to advance should not change stage since it's paused
    run = run_engine.advance_run(run_id)
    assert run.stage == "intent_parse"

    # Resume it
    run = run_engine.resume_run(run_id)
    assert run.status == RunState.running

    # Now it should advance
    run = run_engine.advance_run(run_id)
    assert run.stage == "plan_build"

    # Terminate it
    run = run_engine.terminate_run(run_id)
    assert run.status == RunState.cancelled
    assert run.finished_at is not None

    # Attempt to advance should not change stage since it's cancelled
    run = run_engine.advance_run(run_id)
    assert run.stage == "plan_build"

    events = run_engine.get_run_events(run_id)
    event_types = [e["event_type"] for e in events]
    assert "run_paused" in event_types
    assert "run_resumed" in event_types
    assert "run_terminated" in event_types


def test_p5_d_job_run_queries_and_resume_from_checkpoint(
    run_engine, run_store, workflow_store, scheduler
):
    # Setup job
    job = BackgroundJob(
        job_id="job_2",
        template_id="skill_2",
        user_id="user_2",
        name="test_job_2",
        schedule_type="interval",
        schedule_config_json={"interval_seconds": 1},
        status="pending",
    )
    workflow_store.save_background_job(job)

    # Run the scheduler
    scheduler._check_and_trigger_jobs()

    # Verify Job -> Runs query
    runs = run_store.get_runs_by_job_id("job_2")
    assert len(runs) == 1
    run_id = runs[0].run_id

    # Verify Run -> Job query
    run = run_store.get_run(run_id)
    assert run.source_job_id == "job_2"
    queried_job = workflow_store.get_background_job(run.source_job_id)
    assert queried_job.job_id == "job_2"

    # Advance to generate checkpoints
    # run is already running since scheduler advanced it from queued
    run_engine.advance_run(run_id)  # running -> plan_build

    # Update shared context to simulate work
    run = run_store.get_run(run_id)
    run.shared_context.goal = "Updated Goal"
    run_store.update_run(run)

    time.sleep(1)  # Ensure different created_at

    run_engine.advance_run(run_id)  # plan_build -> subagent_execute

    # Verify checkpoint
    checkpoints = run_engine.get_run_checkpoints(run_id)
    assert len(checkpoints) == 2

    # Let's resume from the older checkpoint (plan_build)
    # The older checkpoint should have the original goal
    old_checkpoint = next(c for c in checkpoints if c.stage == "plan_build")

    # Terminate the run first
    run_engine.terminate_run(run_id)

    # Resume from checkpoint
    resumed_run = run_engine.resume_run_from_checkpoint(
        run_id, old_checkpoint.checkpoint_id
    )

    assert resumed_run.status == RunState.running
    assert resumed_run.stage == "plan_build"
    # Should be the original goal since the snapshot was taken before we updated it
    assert resumed_run.shared_context.goal == "Execute background job test_job_2"


def test_p5_e_legacy_checkpoint_rows_remain_readable(run_store):
    run = RunEngine(run_store).create_run(entry_type="test", goal="legacy checkpoint")
    with sqlite3.connect(run_store.db_path) as conn:
        conn.execute(
            """
            insert into run_checkpoints (
                checkpoint_id, run_id, stage, shared_context_snapshot_json, created_at
            ) values (?, ?, ?, ?, ?)
            """,
            (
                "chk_legacy",
                run.run_id,
                "plan_build",
                '{"goal":"legacy checkpoint","constraints":[],"confirmed_facts":{},"artifact_refs":[],"used_skills":[],"used_tools":[],"used_mcps":[],"data_ingest_sources":[]}',
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    checkpoints = run_store.get_run_checkpoints(run.run_id)
    assert len(checkpoints) == 1
    assert checkpoints[0].checkpoint_id == "chk_legacy"
    assert checkpoints[0].plan_id is None
    assert checkpoints[0].recovery_eligible is False
