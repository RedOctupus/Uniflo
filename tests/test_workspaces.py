from __future__ import annotations

import asyncio
import json
from pathlib import Path

from aiohttp.test_utils import make_mocked_request

from uniflo.agent.context import ContextBuilder
from uniflo.agent.hook import AgentHookContext
from uniflo.agent.tools.workflow import WorkflowTool
from uniflo.api.server import create_app, handle_get_workspace, handle_get_workspace_runs, handle_list_workspaces
from uniflo.assets.store import AssetStore
from uniflo.providers.base import ToolCallRequest
from uniflo.runs.hook import RunTrackingHook
from uniflo.runs.service import RunStore
from uniflo.trace.store import TraceStore
from uniflo.workspaces.hook import TaskWorkspaceHook
from uniflo.workspaces.service import TaskWorkspaceService
from uniflo.workspaces.store import TaskWorkspaceStore


def valid_plan() -> dict:
    return {
        "title": "Prepare next proposal",
        "goal": "Use confirmed context to prepare the next customer proposal.",
        "steps": [
            {
                "id": "review",
                "kind": "tool",
                "name": "read_file",
                "input": {"path": "meeting.md"},
                "expected_output": "Meeting requirements are reviewed.",
            },
            {
                "id": "draft",
                "kind": "reasoning",
                "name": "draft proposal",
                "input": "Use reviewed requirements.",
                "expected_output": "Proposal draft is produced.",
                "depends_on": ["review"],
            },
        ],
    }


def tool_call(name: str, arguments: dict, call_id: str = "call_1") -> ToolCallRequest:
    return ToolCallRequest(id=call_id, name=name, arguments=arguments)


def test_workspace_service_context_gate_and_todos(tmp_path: Path):
    service = TaskWorkspaceService.for_runtime_workspace(tmp_path / "workspace")
    record = service.create(
        title="Customer proposal",
        goal="Prepare proposal",
        user_input="Prepare proposal from meeting notes.",
    )
    service.add_context_ref(
        record.id,
        kind="asset",
        ref_id="asset_confirmed",
        status="confirmed",
        title="Meeting notes",
    )
    service.add_context_ref(
        record.id,
        kind="asset",
        ref_id="asset_recommended",
        status="recommended",
        title="Old quote",
    )
    updated = service.set_execution_plan(record.id, valid_plan())

    summary = service.build_confirmed_context_summary(record.id)

    assert "asset_confirmed" in summary
    assert "asset_recommended" not in summary
    assert [todo.id for todo in updated.todos] == ["todo_review", "todo_draft"]


def test_context_builder_injects_only_confirmed_workspace_context(tmp_path: Path):
    workspace = tmp_path / "workspace"
    asset_store = AssetStore(workspace / "assets" / "assets.json")
    confirmed_asset = asset_store.create(
        type="file",
        title="meeting-notes",
        description="Confirmed meeting notes.",
        path="media/meeting.md",
        source_run_id=None,
        source_trace_event_id=None,
    )
    recommended_asset = asset_store.create(
        type="file",
        title="old-quote",
        description="Unconfirmed quote.",
        path="media/quote.md",
        source_run_id=None,
        source_trace_event_id=None,
    )
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(title="Proposal", goal="Draft proposal", user_input="Draft proposal")
    service.add_context_ref(
        record.id,
        kind="asset",
        ref_id=confirmed_asset.id,
        status="confirmed",
        title="Meeting notes",
    )
    service.add_context_ref(
        record.id,
        kind="asset",
        ref_id=recommended_asset.id,
        status="recommended",
        title="Old quote",
    )

    prompt = ContextBuilder(workspace).build_system_prompt(task_workspace_id=record.id)

    assert "# Workspace Context" in prompt
    assert confirmed_asset.id in prompt
    assert "path=media/meeting.md" in prompt
    assert recommended_asset.id not in prompt
    assert "path=media/quote.md" not in prompt


def test_run_tracking_hook_records_workspace_id(tmp_path: Path):
    run_store = RunStore(tmp_path / "runs.json")
    hook = RunTrackingHook(
        run_store=run_store,
        trace_store=TraceStore(tmp_path / "trace.jsonl"),
        workspace_id="ws_test",
        session_key="workspace:ws_test",
    )
    context = AgentHookContext(
        iteration=0,
        messages=[{"role": "user", "content": "do work"}],
        tool_calls=[tool_call("read_file", {"path": "notes.md"})],
    )

    asyncio.run(hook.before_execute_tools(context))

    assert hook.run_id is not None
    record = run_store.get(hook.run_id)
    assert record is not None
    assert record.workspace_id == "ws_test"
    assert record.session_key == "workspace:ws_test"


def test_workspace_hook_auto_creates_draft_and_captures_plan(tmp_path: Path):
    workspace = tmp_path / "workspace"
    run_store = RunStore(workspace / "runs" / "runs.json")
    trace_store = TraceStore(workspace / "trace" / "events.jsonl")
    run = run_store.create("Prepare proposal")
    service = TaskWorkspaceService(
        store=TaskWorkspaceStore(workspace / "workspaces" / "workspaces.json"),
        run_store=run_store,
    )
    hook = TaskWorkspaceHook(
        workspace_service=service,
        run_store=run_store,
        trace_store=trace_store,
        run_id_getter=lambda: run.id,
        session_key="api:default",
    )
    tool = WorkflowTool(workspace=workspace)
    result = asyncio.run(tool.execute(action="validate_plan", plan=valid_plan()))
    context = AgentHookContext(
        iteration=0,
        messages=[{"role": "user", "content": "Prepare proposal"}],
        tool_calls=[
            tool_call(
                "workflow",
                {"action": "validate_plan", "plan": valid_plan()},
            )
        ],
        tool_results=[result],
        tool_events=[{"name": "workflow", "status": "ok", "detail": "validated"}],
    )

    asyncio.run(hook.before_execute_tools(context))
    asyncio.run(hook.after_iteration(context))

    records = service.list()
    assert len(records) == 1
    record = records[0]
    assert record.status == "draft"
    assert record.run_ids == [run.id]
    assert record.execution_plan is not None
    assert [todo.id for todo in record.todos] == ["todo_review", "todo_draft"]
    assert run_store.get(run.id).workspace_id == record.id


def test_get_api_workspaces_and_runs(tmp_path: Path):
    workspace = tmp_path / "workspace"
    app = create_app(type("Loop", (), {"workspace": workspace})())
    service = app["workspace_service"]
    record = service.create(title="Proposal", goal="Draft proposal", user_input="Draft proposal")
    run = app["run_service"].store.create("Draft proposal", workspace_id=record.id)
    service.add_run(record.id, run.id)

    list_request = make_mocked_request("GET", "/api/workspaces", app=app)
    list_response = asyncio.run(handle_list_workspaces(list_request))
    list_body = json.loads(list_response.body.decode("utf-8"))

    get_request = make_mocked_request(
        "GET",
        f"/api/workspaces/{record.id}",
        match_info={"workspace_id": record.id},
        app=app,
    )
    get_response = asyncio.run(handle_get_workspace(get_request))
    get_body = json.loads(get_response.body.decode("utf-8"))

    runs_request = make_mocked_request(
        "GET",
        f"/api/workspaces/{record.id}/runs",
        match_info={"workspace_id": record.id},
        app=app,
    )
    runs_response = asyncio.run(handle_get_workspace_runs(runs_request))
    runs_body = json.loads(runs_response.body.decode("utf-8"))

    assert list_body["data"][0]["id"] == record.id
    assert get_body["id"] == record.id
    assert runs_body["data"][0]["id"] == run.id
