import os
import uuid

import pytest
from fastapi.testclient import TestClient

from modules.audit_trace.store.run_store import RunStore
from modules.orchestration.api.api import app
from modules.orchestration.run.engine import RunEngine
from shared.schemas.run import Run, RunStage, RunState, SharedContext


@pytest.fixture
def test_db_path(tmp_path):
    return tmp_path / "test_openuniflo.db"


@pytest.fixture
def run_store(test_db_path):
    return RunStore(db_path=test_db_path)


@pytest.fixture
def run_engine(run_store):
    return RunEngine(run_store)


def test_run_schema():
    ctx = SharedContext(goal="test goal")
    run = Run(run_id="run_123", entry_type="test", shared_context=ctx)
    assert run.status == RunState.queued
    assert run.stage == RunStage.intent_parse
    assert run.shared_context.goal == "test goal"


def test_run_store_crud(run_store):
    ctx = SharedContext(goal="test goal")
    run = Run(run_id="run_abc", entry_type="test", shared_context=ctx)
    run_store.create_run(run)
    fetched = run_store.get_run("run_abc")
    assert fetched is not None
    assert fetched.entry_type == "test"

    run.status = RunState.running
    run_store.update_run(run)
    fetched2 = run_store.get_run("run_abc")
    assert fetched2.status == RunState.running


def test_run_engine_flow(run_engine):
    run = run_engine.create_run(entry_type="test_engine", goal="engine test")
    assert run.run_id.startswith("run_")
    assert run.status == RunState.queued

    events = run_engine.get_run_events(run.run_id)
    assert len(events) == 1
    assert events[0]["event_type"] == "run_created"

    run = run_engine.advance_run(run.run_id)
    assert run.status == RunState.running
    assert run.stage == RunStage.intent_parse

    events = run_engine.get_run_events(run.run_id)
    assert len(events) == 2
    assert events[1]["event_type"] == "run_advanced"

    run = run_engine.advance_run(run.run_id)
    assert run.stage == RunStage.plan_build
    events = run_engine.get_run_events(run.run_id)
    assert len(events) == 3


def test_api_submit_creates_run():
    # Use TestClient with app
    client = TestClient(app)
    response = client.post("/workflow/submit", json={"request": "Test submit run"})
    assert response.status_code == 200
    data = response.json()
    assert "run_id" in data

    run_id = data["run_id"]
    status_resp = client.get(f"/run/{run_id}/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["run"]["goal"] == "Test submit run"
    assert status_data["run"]["entry_type"] == "api_submit"


from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch


def test_api_chat_creates_run():
    client = TestClient(app)

    # Mock _prepare_agent to avoid real LLM initialization and execution
    @asynccontextmanager
    async def dummy_prepare_agent(self_obj, session_id):
        agent = MagicMock()
        agent.name = "mock_agent"
        agent.max_steps = 1
        agent.state = 0
        agent.step = AsyncMock(return_value="mock response")
        agent.is_stuck.return_value = False
        msg = MagicMock()
        msg.role = "assistant"
        msg.content = "mock response"
        agent.messages = [msg]

        @asynccontextmanager
        async def dummy_state_context(state):
            yield

        agent.state_context = dummy_state_context

        # We must return the session_id passed in, which is the run_id created just before
        yield agent, session_id

    with patch(
        "modules.orchestration.api.chat_service.ChatAgentRuntime._prepare_agent",
        new=dummy_prepare_agent,
    ):
        response = client.post("/api/chat", json={"prompt": "Test chat run"})
        assert response.status_code == 200
        data = response.json()
        assert "run_id" in data
        assert "session_id" in data

        run_id = data["run_id"]
        status_resp = client.get(f"/run/{run_id}/status")
        assert status_resp.status_code == 200
        status_data = status_resp.json()
        assert status_data["run"]["goal"] == "Test chat run"
        assert status_data["run"]["entry_type"] == "chat"
