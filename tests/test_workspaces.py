from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from aiohttp.test_utils import make_mocked_request

from uniflo.agent.context import ContextBuilder
from uniflo.agent.hook import AgentHookContext
from uniflo.agent.tools.workflow import WorkflowTool
from uniflo.api.server import (
    create_app,
    handle_add_workspace_file_context,
    handle_create_workspace_root,
    handle_delete_workspace,
    handle_upload_workspace_context,
    handle_get_workspace,
    handle_get_workspace_ledger,
    handle_get_workspace_runs,
    handle_list_recommended_workspace_context,
    handle_list_workspaces,
)
from uniflo.assets.store import AssetStore
from uniflo.providers.base import LLMResponse, ToolCallRequest
from uniflo.runs.hook import RunTrackingHook
from uniflo.runs.service import RunStore
from uniflo.trace.store import TraceStore
from uniflo.workspaces.hook import TaskWorkspaceHook
from uniflo.workspaces.service import (
    TaskWorkspaceService,
    _candidate_texts_for_workspace_plan_json,
    _decode_first_json_dict,
)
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


def test_workspace_undo_restores_prior_snapshot(tmp_path: Path):
    service = TaskWorkspaceService.for_runtime_workspace(tmp_path / "workspace")
    record = service.create(title="Original", goal="g", user_input="u")
    before = service.get(record.id)
    assert before is not None
    service.update_fields(record.id, title="Changed")
    assert service.get(record.id).title == "Changed"
    restored = service.undo_last(record.id)
    assert restored.title == before.title
    with pytest.raises(ValueError, match="nothing_to_undo"):
        service.undo_last(record.id)


def test_workspace_undo_to_steps_skips_multiple(tmp_path: Path):
    service = TaskWorkspaceService.for_runtime_workspace(tmp_path / "workspace")
    record = service.create(title="a", goal="g", user_input="u")
    service.update_fields(record.id, title="b")
    service.update_fields(record.id, title="c")
    assert service.get(record.id).title == "c"
    service.undo_to_steps(record.id, 2)
    assert service.get(record.id).title == "a"


def test_workspace_undo_history_has_labels(tmp_path: Path):
    service = TaskWorkspaceService.for_runtime_workspace(tmp_path / "workspace")
    record = service.create(title="a", goal="g", user_input="u")
    service.update_fields(record.id, title="b", undo_label="第一次改名")
    hist = service.list_undo_history(record.id)
    assert len(hist) == 1
    assert hist[0]["steps_back"] == 1
    assert hist[0]["label"] == "第一次改名"
    assert "at" in hist[0]


def test_append_and_delete_plan_step(tmp_path: Path):
    service = TaskWorkspaceService.for_runtime_workspace(tmp_path / "workspace")
    record = service.create(title="t", goal="g", user_input="u")
    service.set_execution_plan(
        record.id,
        {"steps": [{"id": "step_a", "name": "A", "expected_output": "A out"}]},
    )
    extended = service.append_plan_step(record.id, {"name": "B", "expected_output": "B out"})
    assert extended.execution_plan is not None
    assert len(extended.execution_plan["steps"]) == 2
    assert any(str(s.get("id")) == "step_a" for s in extended.execution_plan["steps"])
    trimmed = service.delete_plan_step(extended.id, str(extended.execution_plan["steps"][1]["id"]))
    assert trimmed.execution_plan is not None and len(trimmed.execution_plan["steps"]) == 1


def test_run_plan_step_writes_last_run_output(tmp_path: Path):
    from uniflo.bus.events import OutboundMessage

    class _FakeLoop:
        async def process_direct(self, content, **kwargs):
            _ = content
            return OutboundMessage(channel="x", chat_id="y", content="摘要：需求 A、B。\n下一步：画架构。")

    service = TaskWorkspaceService.for_runtime_workspace(tmp_path / "workspace")
    record = service.create(title="t", goal="g", user_input="u")
    service.set_execution_plan(
        record.id,
        {
            "steps": [
                {
                    "id": "step_a",
                    "name": "提取要点",
                    "expected_output": "要点列表",
                    "checklist": [{"id": "c1", "title": "读文档", "done": False}],
                },
            ],
        },
    )
    with pytest.raises(ValueError, match="confirmed"):
        asyncio.run(service.run_plan_step(record.id, "step_a", _FakeLoop()))
    service.confirm_execution_plan(record.id)
    asyncio.run(service.run_plan_step(record.id, "step_a", _FakeLoop()))
    updated = service.get(record.id)
    assert updated is not None
    st = updated.execution_plan["steps"][0]
    assert st["last_run_output"] == "摘要：需求 A、B。\n下一步：画架构。"
    assert st.get("last_run_at")
    assert st["checklist"][0]["done"] is True
    todo = next(t for t in updated.todos if t.metadata.get("step_id") == "step_a")
    assert todo.status == "done"


def test_ensure_for_task_force_short_input(tmp_path: Path):
    ws = tmp_path / "workspace"
    (ws / "memory").mkdir(parents=True)
    (ws / "USER.md").write_text("u", encoding="utf-8")
    service = TaskWorkspaceService.for_runtime_workspace(ws)
    assert service.ensure_for_task(user_input="no", session_key="api:forced0", force=False) is None
    assert service.ensure_for_task(user_input="no", session_key="api:forced1", force=True) is None
    long_for_relaxed = "x" * 48
    one = service.ensure_for_task(
        user_input=f"请基于以下背景帮我展开说明{long_for_relaxed}",
        session_key="api:forced1",
        force=True,
    )
    assert one is not None
    two = service.ensure_for_task(user_input="yes", session_key="api:forced1", force=True)
    assert two is not None and two.id == one.id


def test_ensure_for_task_skips_lightweight_digest_even_when_forced(tmp_path: Path):
    ws = tmp_path / "workspace"
    (ws / "memory").mkdir(parents=True)
    (ws / "USER.md").write_text("u", encoding="utf-8")
    service = TaskWorkspaceService.for_runtime_workspace(ws)
    assert (
        service.ensure_for_task(
            user_input="把今天的ai资讯帮我总结一下",
            session_key="api:lite-digest",
            force=True,
        )
        is None
    )


def test_ensure_for_task_skips_short_weather_qa(tmp_path: Path):
    ws = tmp_path / "workspace"
    (ws / "memory").mkdir(parents=True)
    (ws / "USER.md").write_text("u", encoding="utf-8")
    service = TaskWorkspaceService.for_runtime_workspace(ws)
    assert service.ensure_for_task(user_input="今天天气怎么样", session_key="api:weather", force=False) is None


def test_ensure_for_task_no_heuristic_auto_without_force(tmp_path: Path):
    ws = tmp_path / "workspace"
    (ws / "memory").mkdir(parents=True)
    (ws / "USER.md").write_text("u", encoding="utf-8")
    service = TaskWorkspaceService.for_runtime_workspace(ws)
    long_complex = (
        "根据上一轮会议纪要整理需求，并输出迁移方案；请先分析现状再写计划，"
        "附件里有多份表格需要汇总，步骤要拆开并说明依赖。"
    )
    assert service.ensure_for_task(user_input=long_complex, session_key="api:no-force", force=False) is None


def test_ensure_for_task_reuses_similar_when_conversation_context_matches(tmp_path: Path):
    """Later short follow-up + prior-turn context should link to an existing workbench task."""
    ws = tmp_path / "workspace"
    (ws / "memory").mkdir(parents=True)
    (ws / "USER.md").write_text("u", encoding="utf-8")
    service = TaskWorkspaceService.for_runtime_workspace(ws)
    existing = service.create(
        title="UniFlo 项目跟进",
        goal="跟踪 UniFlo 交付与运维",
        user_input="关于 UNIFLO 的项目最近怎么样了",
        status="active",
        session_key=None,
    )
    long_for_relaxed = "x" * 48
    follow_up = f"我想看一下定时监控的日志{long_for_relaxed}"
    ctx = f"关于UNIFLO的项目最近怎么样了\n{follow_up}"
    got = service.ensure_for_task(
        user_input=follow_up,
        session_key="api:ctx-match",
        force=True,
        conversation_context=ctx,
    )
    assert got is not None
    assert got.id == existing.id
    assert len(service.list()) == 1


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
        "overlap_keyword prepare client meeting summary",
        workspace_id=None,
        session_key="api:previous",
    )
    memory_dir = workspace / "memory"
    memory_dir.mkdir(parents=True, exist_ok=True)
    (memory_dir / "MEMORY.md").write_text("用户喜欢结构化方案输出。", encoding="utf-8")
    (workspace / "USER.md").write_text("偏好中文、条理清晰、结论先行。", encoding="utf-8")

    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.ensure_for_task(
        user_input="overlap_keyword 根据客户会议记录准备下一次方案，并输出执行计划。\n- 整理客户需求\n- 生成方案初稿",
        session_key="api:session-1",
        force=True,
    )

    assert record is not None
    assert record.status == "draft"
    refs = service.list_context_refs(record.id, status="recommended", enrich=True)
    kinds = {item["kind"] for item in refs}
    assert "asset" in kinds
    assert "memory" not in kinds
    assert any(item["kind"] == "run" for item in refs)
    conf_kinds = {item["kind"] for item in service.list_context_refs(record.id, status="confirmed", enrich=True)}
    assert "memory" in conf_kinds
    assert not any(todo.source == "user_input" for todo in service.get(record.id).todos)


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

    assert "# Task Workspace — Retrieved Context (RAG)" in prompt
    assert confirmed_asset.id in prompt
    assert "media/meeting.md" in prompt
    assert "已确认上下文" in prompt
    assert recommended_asset.id in prompt
    assert "推荐上下文" in prompt


def test_context_builder_injects_confirmed_memory_refs(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "USER.md").write_text("偏好中文、条理清晰、结论先行。", encoding="utf-8")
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

    assert "# Task Workspace — Retrieved Context (RAG)" in prompt
    assert "偏好中文、条理清晰" in prompt or "偏好中文" in prompt
    assert "memory:USER.md" in prompt
    assert "推荐上下文" in prompt
    assert "memory:MEMORY.md" in prompt


def test_context_builder_injects_turn_truth_snapshot_near_user_message(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True, exist_ok=True)
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(title="T", goal="G", user_input="u")
    service.add_todos_from_text(record.id, "- step one\n- step two", source="test")
    service.add_context_ref(
        record.id,
        kind="memory",
        ref_id="memory:MEMORY.md",
        status="recommended",
        title="mem",
    )

    cb = ContextBuilder(workspace)
    msgs = cb.build_messages(
        [],
        "你好",
        channel="api",
        chat_id="c1",
        task_workspace_id=record.id,
    )
    assert msgs[-1]["role"] == "user"
    blob = msgs[-1]["content"]
    assert isinstance(blob, str)
    assert "[任务工作台 — 本回合事实快照" in blob
    assert "todos_progress=0/2" in blob
    assert "禁止在结论中使用" in blob or "禁止声称" in blob
    assert "context_recommended_pending_count=1" in blob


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
        force_task_workspace=True,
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


def test_workspace_hook_auto_created_workspace_bootstraps_context(tmp_path: Path):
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
    memory_dir = workspace / "memory"
    memory_dir.mkdir(parents=True, exist_ok=True)
    (memory_dir / "MEMORY.md").write_text("用户喜欢结构化方案输出。", encoding="utf-8")

    run_store = RunStore(workspace / "runs" / "runs.json")
    trace_store = TraceStore(workspace / "trace" / "events.jsonl")
    run = run_store.create("根据客户会议记录准备下一次方案")
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    hook = TaskWorkspaceHook(
        workspace_service=service,
        run_store=run_store,
        trace_store=trace_store,
        run_id_getter=lambda: run.id,
        session_key="api:default",
        force_task_workspace=True,
    )
    tool = WorkflowTool(workspace=workspace)
    result = asyncio.run(tool.execute(action="validate_plan", plan=valid_plan()))
    context = AgentHookContext(
        iteration=0,
        messages=[
            {
                "role": "user",
                "content": "根据客户会议记录准备下一次方案，并输出执行计划。\n- 整理客户需求\n- 生成方案初稿",
            }
        ],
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

    record = service.list()[0]
    refs = service.list_context_refs(record.id, status="recommended", enrich=True)
    assert any(item["kind"] == "asset" for item in refs)
    assert all(item["kind"] != "memory" for item in refs)
    confirmed = service.list_context_refs(record.id, status="confirmed", enrich=True)
    assert any(item["kind"] == "memory" for item in confirmed)
    assert not any(todo.source == "user_input" for todo in record.todos)


def test_workspace_hook_skips_draft_when_not_force_task_workspace(tmp_path: Path):
    workspace = tmp_path / "workspace"
    run_store = RunStore(workspace / "runs" / "runs.json")
    trace_store = TraceStore(workspace / "trace" / "events.jsonl")
    run = run_store.create("Simple read")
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
        force_task_workspace=False,
    )
    context = AgentHookContext(
        iteration=0,
        messages=[{"role": "user", "content": "Read meeting.md"}],
        tool_calls=[tool_call("read_file", {"path": "meeting.md"})],
    )

    asyncio.run(hook.before_execute_tools(context))

    assert service.list() == []
    assert hook.workspace_id is None

def test_reconcile_execution_plan_todos_after_chat_tools(tmp_path: Path):
    service = TaskWorkspaceService.for_runtime_workspace(tmp_path / "w")
    record = service.create(title="demo", goal="follow up project", user_input="请整理资料并完成定时任务")
    plan = {
        "steps": [
            {
                "id": "organize",
                "name": "整理资料归档",
                "description": "把素材分类移动到对应目录结构中",
                "expected_output": "资料目录结构清晰可查",
            },
            {
                "id": "summary_doc",
                "name": "生成 summary.md",
                "description": "撰写 investor/summary.md 汇总",
                "expected_output": "summary.md",
            },
            {
                "id": "polling",
                "name": "状态看板巡检",
                "description": "每 3 分钟更新 STATUS.md 并检查 GitHub",
                "expected_output": "cron 周期性任务就绪",
            },
        ]
    }
    service.set_execution_plan(record.id, plan)

    transcript = [
        {"role": "user", "content": "按计划执行"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "c1",
                    "type": "function",
                    "function": {"name": "file_manage", "arguments": "{}"},
                }
            ],
        },
        {"role": "tool", "tool_call_id": "c1", "content": "OK move -> 资料归档/演示/x.md"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "c2",
                    "type": "function",
                    "function": {"name": "write_file", "arguments": "{}"},
                }
            ],
        },
        {
            "role": "tool",
            "tool_call_id": "c2",
            "content": "Successfully wrote 120 characters to investor/summary.md",
        },
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "c3",
                    "type": "function",
                    "function": {"name": "cron", "arguments": "{}"},
                }
            ],
        },
        {"role": "tool", "tool_call_id": "c3", "content": "Created job 'poll' (id: cron-xyz)"},
        {"role": "assistant", "content": "搞定了：资料已就位，summary.md 写好，cron 已配置。"},
    ]

    refreshed = service.reconcile_execution_plan_todos_from_turn_transcript(record.id, transcript)
    assert refreshed is not None
    statuses = {t.id: t.status for t in refreshed.todos if t.source == "execution_plan"}
    assert statuses.get("todo_organize") == "done"
    assert statuses.get("todo_summary_doc") == "done"
    assert statuses.get("todo_polling") == "done"


def test_reconcile_skips_execution_plan_when_tools_failed(tmp_path: Path):
    service = TaskWorkspaceService.for_runtime_workspace(tmp_path / "w")
    record = service.create(title="t", goal="g", user_input="u")
    plan = {
        "steps": [
            {
                "id": "only_step",
                "name": "写 summary.md",
                "description": "",
                "expected_output": "写入 summary.md 文件内容",
            }
        ]
    }
    service.set_execution_plan(record.id, plan)

    msgs = [
        {"role": "user", "content": "go"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "c1",
                    "type": "function",
                    "function": {"name": "write_file", "arguments": "{}"},
                }
            ],
        },
        {"role": "tool", "tool_call_id": "c1", "content": "Error writing file: permission denied"},
        {"role": "assistant", "content": "我好像写不进去文件。"},
    ]
    refreshed = service.reconcile_execution_plan_todos_from_turn_transcript(record.id, msgs)
    assert refreshed is not None
    assert all(t.status == "pending" for t in refreshed.todos if t.source == "execution_plan")


def test_discover_does_not_recommend_irrelevant_foreign_runs(tmp_path: Path):
    workspace = tmp_path / "workspace"
    run_store = RunStore(workspace / "runs" / "runs.json")
    run_store.create("alpha beta gamma spectroscopy notes", workspace_id=None)
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(title="Task", goal="g", user_input="epsilon zeta procurement checklist")
    service.bootstrap_workspace(record.id, record.user_input)
    recommended = service.list_context_refs(record.id, status="recommended")
    assert not any(item["kind"] == "run" for item in recommended)


def test_workspace_scoped_run_is_auto_confirmed_in_context(tmp_path: Path):
    workspace = tmp_path / "workspace"
    run_store = RunStore(workspace / "runs" / "runs.json")
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(title="Task", goal="g", user_input="u")
    run = run_store.create("workspace chat turn", workspace_id=record.id)
    service.add_run(record.id, run.id)
    service.ensure_workspace_scoped_run_confirmed(record.id, run.id)
    confirmed = service.list_context_refs(record.id, status="confirmed")
    assert any(item["kind"] == "run" and item["ref_id"] == run.id for item in confirmed)


def test_record_result_uses_first_content_line_as_title_and_replaces_by_run(tmp_path: Path):
    workspace = tmp_path / "workspace"
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(title="T", goal="g", user_input="u")
    run_id = "run_rec_1"
    service.record_result(
        record.id,
        run_id=run_id,
        content="已完成：生成配置说明\n\n以下为细节。",
        user_input="",
    )
    updated = service.get(record.id)
    assert updated is not None
    assert len(updated.result_refs) == 1
    assert updated.result_refs[0].title == "已完成：生成配置说明"
    assert updated.result_refs[0].ref_id == run_id
    service.record_result(
        record.id,
        run_id=run_id,
        content="更新后的结论。\n第二段",
        user_input="",
    )
    again = service.get(record.id)
    assert len(again.result_refs) == 1
    assert again.result_refs[0].title == "更新后的结论。"


def test_record_result_title_truncates_before_numbered_list_colon(tmp_path: Path):
    workspace = tmp_path / "workspace"
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(title="T", goal="g", user_input="u")
    service.record_result(
        record.id,
        run_id="run_enum",
        content="从当前检查来看，目前没有待执行的周期性或定时任务：1. 检查 cron\n2. 其他",
        user_input="",
    )
    updated = service.get(record.id)
    assert updated is not None
    title = updated.result_refs[0].title
    assert "1." not in title
    assert "周期性" in title or "待执行" in title


def test_record_result_title_truncates_parenthetical_noise(tmp_path: Path):
    workspace = tmp_path / "workspace"
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(title="T", goal="g", user_input="u")
    service.record_result(
        record.id,
        run_id="run_paren",
        content="工作区目录下主要是系统配置文件 (sessions、memory、trace 等)，未发现业务脚本文件。",
        user_input="",
    )
    updated = service.get(record.id)
    assert updated is not None
    assert "(" not in (updated.result_refs[0].title or "")
    assert "系统配置文件" in (updated.result_refs[0].title or "")


def test_workspace_run_confirmed_context_uses_assistant_line_as_title(tmp_path: Path):
    workspace = tmp_path / "workspace"
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    run_store = service.run_store
    assert run_store is not None
    record = service.create(title="T", goal="g", user_input="用户提问正文")
    run = run_store.create("用户提问正文", workspace_id=record.id)
    run_store.update(
        run.id,
        status="succeeded",
        output="已完成：导出汇总表\n\n详情请见附件说明。",
    )
    service.ensure_workspace_scoped_run_confirmed(record.id, run.id)
    updated = service.get(record.id)
    assert updated is not None
    cref = next(r for r in updated.context_refs if r.kind == "run" and r.ref_id == run.id)
    assert cref.title == "已完成：导出汇总表"
    assert "导出汇总表" in (cref.description or "")


@pytest.mark.asyncio
async def test_record_result_async_skips_llm_for_short_reply(tmp_path: Path):
    workspace = tmp_path / "workspace"
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(title="T", goal="g", user_input="u")

    class _Prov:
        async def chat_with_retry(self, *_a, **_k) -> LLMResponse:  # noqa: ANN001
            raise AssertionError("LLM must not run for trivial outputs")

    loop = SimpleNamespace(consolidator=SimpleNamespace(provider=_Prov(), model="m"))

    updated = await service.record_result_async(
        record.id,
        run_id="r1",
        content="短文",
        user_input="",
        agent_loop=loop,
    )

    assert len(updated.result_refs) == 1
    assert updated.result_refs[0].title == "短文"


@pytest.mark.asyncio
async def test_record_result_async_uses_llm_one_line_title(tmp_path: Path):
    workspace = tmp_path / "workspace"
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    record = service.create(title="T", goal="g", user_input="u")

    long_body = "段落说明：\n" + ("单行很长 " * 40)

    class _Prov:
        async def chat_with_retry(self, *_a, **_k) -> LLMResponse:  # noqa: ANN001
            return LLMResponse(content="摘要：已由模型压缩的一行陈述", finish_reason="stop")

    loop = SimpleNamespace(consolidator=SimpleNamespace(provider=_Prov(), model="m"))

    updated = await service.record_result_async(
        record.id,
        run_id="r2",
        content=long_body,
        user_input="请整理输出",
        agent_loop=loop,
    )

    assert len(updated.result_refs) == 1
    assert "模型压缩" in (updated.result_refs[0].title or "")
    assert "摘要：" not in (updated.result_refs[0].title or "")


@pytest.mark.asyncio
async def test_enrich_workspace_run_context_swaps_title_via_llm(tmp_path: Path):
    workspace = tmp_path / "workspace"
    service = TaskWorkspaceService.for_runtime_workspace(workspace)
    rs = service.run_store
    assert rs is not None
    record = service.create(title="Job", goal="goal", user_input="u")
    run = rs.create("用户问题文本", workspace_id=record.id)
    rs.update(run.id, status="succeeded", output="章节一\n结论：全部完成。\n" + ("细节 " * 80))
    service.ensure_workspace_scoped_run_confirmed(record.id, run.id)
    heuristic = service.get(record.id)
    cref0 = next(r for r in heuristic.context_refs if r.kind == "run" and r.ref_id == run.id)
    assert cref0.title == "章节一"

    class _Prov:
        async def chat_with_retry(self, *_a, **_k) -> LLMResponse:  # noqa: ANN001
            return LLMResponse(content="LLM 版历史单行标题", finish_reason="stop")

    fake_loop = SimpleNamespace(consolidator=SimpleNamespace(provider=_Prov(), model="m"))
    await service.enrich_workspace_run_context_llm_summary(record.id, run.id, fake_loop)
    after = service.get(record.id)
    cref1 = next(r for r in after.context_refs if r.kind == "run" and r.ref_id == run.id)
    assert cref1.title == "LLM 版历史单行标题"
    assert cref1.metadata.get("run_title_source") == "llm"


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
    assert not any(todo.source == "result" for todo in updated.todos)


class _JsonRequest:
    def __init__(self, app: Any, workspace_id: str, body: dict[str, Any]) -> None:
        self.app = app
        self.match_info = {"workspace_id": workspace_id}
        self._body = body

    async def json(self) -> dict[str, Any]:
        return self._body


class _MultipartPart:
    def __init__(self, name: str, data: bytes, filename: str | None = None) -> None:
        self.name = name
        self._data = data
        self.filename = filename

    async def read(self) -> bytes:
        return self._data


class _MultipartReader:
    def __init__(self, parts: list[_MultipartPart]) -> None:
        self._parts = list(parts)

    async def next(self) -> _MultipartPart | None:
        if not self._parts:
            return None
        return self._parts.pop(0)


class _MultipartRequest:
    def __init__(self, app: Any, workspace_id: str, parts: list[_MultipartPart]) -> None:
        self.app = app
        self.match_info = {"workspace_id": workspace_id}
        self._parts = parts

    async def multipart(self) -> _MultipartReader:
        return _MultipartReader(self._parts)


def test_api_workspace_file_context_adds_file_as_confirmed_asset(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "brief.md").write_text("proposal context", encoding="utf-8")
    app = create_app(SimpleNamespace(workspace=workspace))
    record = app["workspace_service"].create(title="Proposal", goal="Draft", user_input="Draft")
    request = _JsonRequest(app, record.id, {"root": "workspace", "paths": ["brief.md"]})
    response = asyncio.run(handle_add_workspace_file_context(request))  # type: ignore[arg-type]
    body = json.loads(response.body.decode("utf-8"))

    assert response.status == 200
    assert body["data"][0]["status"] == "confirmed"
    asset = app["asset_store"].get(body["data"][0]["ref_id"])
    assert asset is not None
    assert asset.type == "file"
    assert asset.metadata["storage_root"] == "workspace"
    assert asset.metadata["rel_path"] == "brief.md"
    assert asset.metadata["entry_type"] == "file"


def test_api_workspace_file_context_adds_directory_metadata(tmp_path: Path):
    workspace = tmp_path / "workspace"
    (workspace / "docs").mkdir(parents=True)
    app = create_app(SimpleNamespace(workspace=workspace))
    record = app["workspace_service"].create(title="Docs", goal="Read docs", user_input="Read docs")
    request = _JsonRequest(app, record.id, {"root": "workspace", "paths": ["docs"]})
    response = asyncio.run(handle_add_workspace_file_context(request))  # type: ignore[arg-type]
    body = json.loads(response.body.decode("utf-8"))

    assert response.status == 200
    asset = app["asset_store"].get(body["data"][0]["ref_id"])
    assert asset is not None
    assert asset.metadata["entry_type"] == "directory"
    assert body["data"][0]["metadata"]["entry_type"] == "directory"


def test_api_workspace_file_context_rejects_path_traversal(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (tmp_path / "outside.md").write_text("secret", encoding="utf-8")
    app = create_app(SimpleNamespace(workspace=workspace))
    record = app["workspace_service"].create(title="Safe", goal="Safe", user_input="Safe")
    request = _JsonRequest(app, record.id, {"root": "workspace", "paths": ["../outside.md"]})
    response = asyncio.run(handle_add_workspace_file_context(request))  # type: ignore[arg-type]
    body = json.loads(response.body.decode("utf-8"))

    assert response.status == 400
    assert "outside selected root" in body["error"]["message"]


def test_api_workspace_upload_context_creates_file_asset(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    media = tmp_path / "media"
    (media / "api").mkdir(parents=True)
    monkeypatch.setattr(
        "uniflo.api.server.get_media_dir",
        lambda channel=None: (media / channel if channel else media),
    )
    app = create_app(SimpleNamespace(workspace=workspace))
    record = app["workspace_service"].create(title="Upload", goal="Use upload", user_input="Use upload")
    request = _MultipartRequest(
        app,
        record.id,
        [_MultipartPart("status", b"confirmed"), _MultipartPart("files", b"uploaded context", "notes.txt")],
    )
    response = asyncio.run(handle_upload_workspace_context(request))  # type: ignore[arg-type]
    body = json.loads(response.body.decode("utf-8"))

    assert response.status == 200
    asset = app["asset_store"].get(body["data"][0]["ref_id"])
    assert asset is not None
    assert asset.metadata["storage_root"] == "media"
    assert asset.metadata["entry_type"] == "file"
    assert asset.metadata["upload_filename"] == "notes.txt"
    assert asset.metadata.get("content_sha256")
    assert body["data"][0]["status"] == "confirmed"


def test_api_workspace_upload_context_dedupes_identical_bytes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    media = tmp_path / "media"
    (media / "api").mkdir(parents=True)
    monkeypatch.setattr(
        "uniflo.api.server.get_media_dir",
        lambda channel=None: (media / channel if channel else media),
    )
    app = create_app(SimpleNamespace(workspace=workspace))
    record = app["workspace_service"].create(title="Upload", goal="Use upload", user_input="Use upload")
    part = [_MultipartPart("status", b"confirmed"), _MultipartPart("files", b"same bytes", "a.txt")]
    for _ in range(2):
        request = _MultipartRequest(app, record.id, part)
        response = asyncio.run(handle_upload_workspace_context(request))  # type: ignore[arg-type]
        assert response.status == 200

    stored = app["workspace_service"].get(record.id)
    assert stored is not None
    assert len(stored.context_refs) == 1
    assert len(app["asset_store"].list()) == 1
    api_files = list((media / "api").iterdir())
    assert len(api_files) == 1


def test_api_workspace_file_context_dedupes_duplicate_additions(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "brief.md").write_text("proposal context", encoding="utf-8")
    app = create_app(SimpleNamespace(workspace=workspace))
    record = app["workspace_service"].create(title="Proposal", goal="Draft", user_input="Draft")
    for _ in range(2):
        request = _JsonRequest(app, record.id, {"root": "workspace", "paths": ["brief.md"]})
        response = asyncio.run(handle_add_workspace_file_context(request))  # type: ignore[arg-type]
        assert response.status == 200

    stored = app["workspace_service"].get(record.id)
    assert stored is not None
    assert len(stored.context_refs) == 1
    assert len(app["asset_store"].list()) == 1


def test_api_custom_workspace_root_can_be_used_for_file_context(tmp_path: Path):
    workspace = tmp_path / "workspace"
    materials = tmp_path / "materials"
    materials.mkdir()
    (materials / "brief.md").write_text("custom root context", encoding="utf-8")
    app = create_app(SimpleNamespace(workspace=workspace))
    root_request = _JsonRequest(
        app,
        "",
        {"label": "客户资料", "path": str(materials)},
    )
    root_response = asyncio.run(handle_create_workspace_root(root_request))  # type: ignore[arg-type]
    root_body = json.loads(root_response.body.decode("utf-8"))
    record = app["workspace_service"].create(title="Proposal", goal="Draft", user_input="Draft")

    context_request = _JsonRequest(
        app,
        record.id,
        {"root": root_body["root"]["id"], "paths": ["brief.md"]},
    )
    context_response = asyncio.run(handle_add_workspace_file_context(context_request))  # type: ignore[arg-type]
    context_body = json.loads(context_response.body.decode("utf-8"))

    assert root_response.status == 200
    assert root_body["root"]["source"] == "custom"
    assert root_body["root"]["path"] == str(materials.resolve())
    assert context_response.status == 200
    asset = app["asset_store"].get(context_body["data"][0]["ref_id"])
    assert asset is not None
    assert asset.metadata["storage_root"] == root_body["root"]["id"]
    assert asset.metadata["rel_path"] == "brief.md"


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


def test_api_delete_workspace(tmp_path: Path):
    workspace = tmp_path / "workspace"
    app = create_app(SimpleNamespace(workspace=workspace))
    service = app["workspace_service"]
    record = service.create(title="Tmp", goal="G", user_input="G")

    del_req = make_mocked_request(
        "DELETE",
        f"/api/workspaces/{record.id}",
        match_info={"workspace_id": record.id},
        app=app,
    )
    del_resp = asyncio.run(handle_delete_workspace(del_req))
    assert del_resp.status == 204

    get_req = make_mocked_request(
        "GET",
        f"/api/workspaces/{record.id}",
        match_info={"workspace_id": record.id},
        app=app,
    )
    get_resp = asyncio.run(handle_get_workspace(get_req))
    assert get_resp.status == 404


def test_workspace_run_list_hides_api_sidebar_chat_sessions(tmp_path: Path):
    """侧栏 workspace API 会话使用 workspace:<id> session_key；执行计划步骤使用 ws:<id>。"""
    workspace = tmp_path / "workspace"
    app = create_app(SimpleNamespace(workspace=workspace))
    service = app["workspace_service"]
    record = service.create(title="Job", goal="Goals", user_input="Goals")

    sidebar = app["run_service"].store.create(
        "这次运行要解决什么",
        workspace_id=record.id,
        session_key=f"workspace:{record.id}",
    )
    plan_like = app["run_service"].store.create(
        "请先阅读资料",
        workspace_id=record.id,
        session_key=f"ws:{record.id}",
    )
    ids = [r.id for r in service._workspace_runs(record.id)]
    assert sidebar.id not in ids
    assert ids == [plan_like.id]


def test_workspace_plan_json_extracts_from_markdown_fence() -> None:
    inner = '{"steps": [{"id": "s1", "name": "Research"}]}'
    raw = f"以下为计划：\n```json\n{inner}\n```\n"
    cands = _candidate_texts_for_workspace_plan_json(raw, None)
    plan = _decode_first_json_dict(cands)
    assert plan == json.loads(inner)


def test_workspace_plan_json_falls_back_to_reasoning_channel() -> None:
    inner = '{"steps": [{"id": "r1"}]}'
    reasoning = f"\n\n```json\n{inner}\n```"
    cands = _candidate_texts_for_workspace_plan_json("", reasoning)
    plan = _decode_first_json_dict(cands)
    assert plan == json.loads(inner)
