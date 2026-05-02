from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

from aiohttp.test_utils import make_mocked_request

from uniflo.agent.context import ContextBuilder
from uniflo.agent.hook import AgentHookContext
from uniflo.agent.tools.workflow import WorkflowTool
from uniflo.api.server import (
    create_app,
    handle_get_workspace,
    handle_get_workspace_ledger,
    handle_get_workspace_runs,
    handle_list_recommended_workspace_context,
    handle_list_workspaces,
)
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


def test_workspace_service_auto_bootstrap_discovers_asset_run_and_memory_refs(tmp_path: Path):
    workspace = tmp_path / "workspace"
    asset_store = AssetStore(workspace / "assets" / "assets.json")
    asset_store.create(
        type="file",
        title="客户会议记录",
        description="包含客户需求和下一步方案方向。",
        path="media/meeting.md",
        source_run_id=None,
        source_trace_event_id=None,
    )
    run_store = RunStore(workspace / "runs" / "runs.json")
    run_store.create(
        "根据客户会议记录输出方案摘要",
        workspace_id=None,
        session_key="api:previous",
    )
    memory_dir = workspace / "memory"
    memory_dir.mkdir(parents=True, exist_ok=True)
    (memory_dir / "MEMORY.md").write_text("用户喜欢结构化方案输出。", encoding="utf-8")
    (workspace / "USER.md").write_text("偏好中文、条理清晰、结论先行。", encoding="utf-8")

    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.ensure_for_task(
        user_input="根据客户会议记录准备下一次方案，并输出执行计划。\n- 整理客户需求\n- 生成方案初稿",
        session_key="api:session-1",
    )

    assert record is not None
    assert record.status == "draft"
    refs = service.list_context_refs(record.id, status="recommended", enrich=True)
    kinds = {item["kind"] for item in refs}
    assert "asset" in kinds
    assert "memory" in kinds
    assert any(item["kind"] == "run" for item in refs)
    assert any(todo.source == "user_input" for todo in service.get(record.id).todos)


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


def test_context_builder_injects_confirmed_memory_refs(tmp_path: Path):
    workspace = tmp_path / "workspace"
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(title="Proposal", goal="Draft proposal", user_input="Draft proposal")
    service.add_context_ref(
        record.id,
        kind="memory",
        ref_id="memory:USER.md",
        status="confirmed",
        title="User preferences",
        description="中文输出",
        metadata={"source": "memory:USER.md", "snippet": "偏好中文、条理清晰。"},
    )
    service.add_context_ref(
        record.id,
        kind="memory",
        ref_id="memory:MEMORY.md",
        status="recommended",
        title="Long-term memory",
        description="结构化方案输出",
        metadata={"source": "memory:MEMORY.md", "snippet": "用户喜欢结构化方案输出。"},
    )

    prompt = ContextBuilder(workspace).build_system_prompt(task_workspace_id=record.id)

    assert "偏好中文、条理清晰" in prompt
    assert "用户喜欢结构化方案输出" not in prompt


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


def test_workspace_hook_records_context_snapshot_and_structured_results(tmp_path: Path):
    workspace = tmp_path / "workspace"
    run_store = RunStore(workspace / "runs" / "runs.json")
    trace_store = TraceStore(workspace / "trace" / "events.jsonl")
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(
        title="Proposal",
        goal="Prepare proposal",
        user_input="Prepare proposal",
        status="draft",
        session_key="api:proposal",
    )
    service.add_context_ref(
        record.id,
        kind="memory",
        ref_id="memory:USER.md",
        status="confirmed",
        title="User preferences",
        metadata={"snippet": "结论先行"},
    )
    run = run_store.create("Prepare proposal", workspace_id=record.id, session_key="api:proposal")
    hook = TaskWorkspaceHook(
        workspace_service=service,
        run_store=run_store,
        trace_store=trace_store,
        run_id_getter=lambda: run.id,
        workspace_id=record.id,
        session_key="api:proposal",
    )
    context = AgentHookContext(
        iteration=0,
        messages=[{"role": "user", "content": "Prepare proposal"}],
        tool_calls=[tool_call("read_file", {"path": "meeting.md"})],
        tool_results=["notes"],
        tool_events=[{"name": "read_file", "status": "ok", "detail": "loaded"}],
        final_content="Proposal draft\n- Send follow-up email",
    )

    asyncio.run(hook.before_execute_tools(context))
    asyncio.run(hook.after_iteration(context))

    events = trace_store.list_for_run(run.id)
    snapshot = next(event for event in events if event.type == "workspace_context_resolved")
    assert snapshot.data["workspace_id"] == record.id
    assert snapshot.data["context_refs"][0]["kind"] == "memory"
    updated = service.get(record.id)
    assert any(result.kind == "proposal" for result in updated.result_refs)
    assert any(todo.source == "result" for todo in updated.todos)


def test_get_api_workspaces_runs_recommended_context_and_ledger(tmp_path: Path):
    workspace = tmp_path / "workspace"
    app = create_app(SimpleNamespace(workspace=workspace))
    service = app["workspace_service"]
    record = service.create(title="Proposal", goal="Draft proposal", user_input="Draft proposal")
    run = app["run_service"].store.create("Draft proposal", workspace_id=record.id)
    service.add_run(record.id, run.id)
    service.add_context_ref(
        record.id,
        kind="memory",
        ref_id="memory:USER.md",
        status="recommended",
        title="User preferences",
        metadata={"snippet": "偏好中文"},
    )
    app["trace_store"].append(
        run.id,
        "workspace_context_resolved",
        {"workspace_id": record.id, "context_refs": [{"kind": "memory", "ref_id": "memory:USER.md"}]},
    )
    app["trace_store"].append(
        run.id,
        "tool_calls_planned",
        {"iteration": 0, "tool_calls": [{"name": "workflow"}]},
    )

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

    recommended_request = make_mocked_request(
        "GET",
        f"/api/workspaces/{record.id}/context/recommended",
        match_info={"workspace_id": record.id},
        app=app,
    )
    recommended_response = asyncio.run(handle_list_recommended_workspace_context(recommended_request))
    recommended_body = json.loads(recommended_response.body.decode("utf-8"))

    ledger_request = make_mocked_request(
        "GET",
        f"/api/workspaces/{record.id}/ledger",
        match_info={"workspace_id": record.id},
        app=app,
    )
    ledger_response = asyncio.run(handle_get_workspace_ledger(ledger_request))
    ledger_body = json.loads(ledger_response.body.decode("utf-8"))

    assert list_body["data"][0]["id"] == record.id
    assert get_body["id"] == record.id
    assert runs_body["data"][0]["id"] == run.id
    assert recommended_body["data"][0]["resolved"]["snippet"] == "偏好中文"
    assert ledger_body["runs"][0]["tools"] == ["workflow"]
