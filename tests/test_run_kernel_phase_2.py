"""
Phase 2 Run Kernel Tests
------------------------
Execution Requirements:
- Please use the project's official virtual environment (.venv) or a Python 3.10+ interpreter.
- Do NOT use the macOS default system python3 (which may be Python 3.9) because some modules (e.g. chart_visualization) use Python 3.10+ syntax like `str | None`, causing unrelated test failures.
- To run Phase 2 tests only: `pytest tests/test_run_kernel_phase_2.py -v`
- To run all regression tests: `.venv/bin/pytest tests/ -v` or ensure your active python is 3.10+.

This test file verifies the minimal skeleton for Phase 2:
1. Sub-agent schema constructors.
2. `agent_runs` CRUD in RunStore.
3. Coordinator minimal task generation, role assignment, and SharedContext updating.
"""

import os
import sqlite3
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest

from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.run.coordinator import Coordinator
from modules.orchestration.run.engine import RunEngine
from shared.schemas.run import Run, RunStage, RunState, SharedContext
from shared.schemas.subagent import (
    AgentRun,
    AgentRunStatus,
    LocalMemory,
    SubAgentResult,
    SubAgentTask,
    SubAgentTaskStatus,
)


@pytest.fixture
def temp_db_path():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield Path(path)
    os.remove(path)


@pytest.fixture
def run_store(temp_db_path):
    return RunStore(db_path=temp_db_path)


def test_schema_constructors():
    """P2-E: Test sub-agent schemas construction."""
    task = SubAgentTask(
        task_id="task_1",
        run_id="run_1",
        assigned_role="analyst",
        objective="Analyze data",
    )
    assert task.status == SubAgentTaskStatus.pending
    assert task.assigned_role == "analyst"

    arun = AgentRun(
        agent_run_id="arun_1",
        run_id="run_1",
        agent_role="analyst",
    )
    assert arun.status == AgentRunStatus.running
    assert arun.run_id == "run_1"

    local_mem = LocalMemory(messages=[{"role": "system", "content": "hi"}])
    assert len(local_mem.messages) == 1

    result = SubAgentResult(
        task_id="task_1",
        agent_run_id="arun_1",
        summary="Analysis complete",
    )
    assert result.summary == "Analysis complete"


def test_agent_runs_store(run_store):
    """P2-E: Test agent_runs CRUD in RunStore."""
    run_id = "run_test_store"
    # Note: run_id should technically exist in `runs` table if there are foreign keys,
    # but RunStore doesn't enforce FK right now. Let's create a run just in case.
    run = Run(
        run_id=run_id,
        entry_type="test",
        status=RunState.queued,
        stage=RunStage.intent_parse,
    )
    run_store.create_run(run)

    # Create AgentRun
    arun_id = "arun_test_1"
    now = datetime.now(timezone.utc).replace(microsecond=0)
    arun = AgentRun(
        agent_run_id=arun_id,
        run_id=run_id,
        subtask_id="task_1",
        agent_role="analyst",
        status=AgentRunStatus.running,
        started_at=now,
    )
    run_store.create_agent_run(arun)

    # Get AgentRun
    fetched = run_store.get_agent_run(arun_id)
    assert fetched is not None
    assert fetched.agent_run_id == arun_id
    assert fetched.status == AgentRunStatus.running

    # Update AgentRun
    fetched.status = AgentRunStatus.completed
    fetched.finished_at = datetime.now(timezone.utc).replace(microsecond=0)
    fetched.output_summary = "Done."
    run_store.update_agent_run(fetched)

    # Verify update
    updated = run_store.get_agent_run(arun_id)
    assert updated.status == AgentRunStatus.completed
    assert updated.output_summary == "Done."
    assert updated.finished_at == fetched.finished_at

    # List AgentRuns
    aruns = run_store.list_agent_runs(run_id)
    assert len(aruns) == 1
    assert aruns[0].agent_run_id == arun_id


def test_coordinator_minimal(run_store):
    """P2-E: Test Coordinator task generation, role assignment, and SharedContext update."""
    engine = RunEngine(run_store)
    run = engine.create_run(
        entry_type="test",
        goal="Analyze the sales data and generate a report",
    )

    coordinator = Coordinator(run_store)

    # 1. Generate SubAgentTask
    tasks = coordinator.plan_tasks(run)
    assert len(tasks) > 0

    # Verify subtask events were logged
    events = run_store.list_run_events(run.run_id)
    subtask_events = [e for e in events if e["event_type"] == "subtask_created"]
    assert len(subtask_events) == len(tasks)

    # 2. Execute tasks sequentially and update SharedContext
    coordinator.execute_tasks(run, tasks)

    for task in tasks:
        assert task.status == SubAgentTaskStatus.completed

    # Verify agent_run_started and agent_run_completed events
    events = run_store.list_run_events(run.run_id)
    arun_start_events = [e for e in events if e["event_type"] == "agent_run_started"]
    arun_complete_events = [
        e for e in events if e["event_type"] == "agent_run_completed"
    ]
    assert len(arun_start_events) == len(tasks)
    assert len(arun_complete_events) == len(tasks)

    # Verify AgentRuns are saved in the DB
    agent_runs = run_store.list_agent_runs(run.run_id)
    assert len(agent_runs) == len(tasks)
    for arun in agent_runs:
        assert arun.status == AgentRunStatus.completed
        assert arun.output_summary is not None

    # Verify SharedContext is updated
    updated_run = run_store.get_run(run.run_id)
    assert len(updated_run.shared_context.confirmed_facts) >= len(tasks)
    for task in tasks:
        fact_key = f"result_{task.task_id}"
        assert fact_key in updated_run.shared_context.confirmed_facts
        assert "Completed" in updated_run.shared_context.confirmed_facts[fact_key]
