from __future__ import annotations

import asyncio
import json
from pathlib import Path

from uniflo.agent.hook import AgentHookContext
from uniflo.agent.loop import AgentLoop
from uniflo.agent.skills import SkillsLoader
from uniflo.agent.tools.workflow import WorkflowTool
from uniflo.agent.workflow import (
    render_second_level_skill,
    second_level_skill_path,
    validate_workflow_plan,
)
from uniflo.bus.queue import MessageBus
from uniflo.providers.base import LLMProvider, LLMResponse, ToolCallRequest
from uniflo.runs.hook import RunTrackingHook
from uniflo.runs.service import RunStore
from uniflo.trace.store import TraceStore


class FakeProvider(LLMProvider):
    def __init__(self) -> None:
        super().__init__()

    async def chat(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
        tool_choice: str | dict | None = None,
    ) -> LLMResponse:
        return LLMResponse(content="ok")

    def get_default_model(self) -> str:
        return "fake"


def valid_plan() -> dict:
    return {
        "workflow_id": "wf_test",
        "title": "Research and summarize",
        "goal": "Research a topic and produce a concise summary.",
        "steps": [
            {
                "id": "research",
                "kind": "tool",
                "name": "web_search",
                "input": {"query": "topic"},
                "expected_output": "Relevant source list.",
                "depends_on": [],
            },
            {
                "id": "summarize",
                "kind": "reasoning",
                "name": "summarize findings",
                "input": "Use research output.",
                "expected_output": "Final concise summary.",
                "depends_on": ["research"],
            },
        ],
    }


def make_context(
    *,
    tool_calls: list[ToolCallRequest],
    tool_results: list[object],
    tool_events: list[dict[str, str]],
) -> AgentHookContext:
    return AgentHookContext(
        iteration=0,
        messages=[{"role": "user", "content": "do a complex task"}],
        tool_calls=tool_calls,
        tool_results=tool_results,
        tool_events=tool_events,
    )


def test_workflow_lifecycle_is_always_loaded(tmp_path: Path):
    loader = SkillsLoader(tmp_path / "workspace")

    assert "workflow-lifecycle" in loader.get_always_skills()


def test_agent_loop_registers_workflow_tool(tmp_path: Path):
    loop = AgentLoop(
        bus=MessageBus(),
        provider=FakeProvider(),
        workspace=tmp_path / "workspace",
    )

    assert loop.tools.has("workflow")


def test_validate_workflow_plan_accepts_valid_plan():
    normalized, errors = validate_workflow_plan(valid_plan())

    assert errors == []
    assert normalized is not None
    assert normalized.title == "Research and summarize"
    assert normalized.steps[1].depends_on == ["research"]


def test_validate_workflow_plan_rejects_empty_steps():
    plan = valid_plan()
    plan["steps"] = []

    normalized, errors = validate_workflow_plan(plan)

    assert normalized is None
    assert "steps must be a non-empty list" in errors


def test_validate_workflow_plan_rejects_unknown_kind():
    plan = valid_plan()
    plan["steps"][0]["kind"] = "dag"

    normalized, errors = validate_workflow_plan(plan)

    assert normalized is None
    assert any("kind must be one of" in error for error in errors)


def test_validate_workflow_plan_rejects_duplicate_step_id():
    plan = valid_plan()
    plan["steps"][1]["id"] = "research"

    normalized, errors = validate_workflow_plan(plan)

    assert normalized is None
    assert "steps[1].id duplicates 'research'" in errors


def test_validate_workflow_plan_rejects_unknown_dependency():
    plan = valid_plan()
    plan["steps"][1]["depends_on"] = ["missing"]

    normalized, errors = validate_workflow_plan(plan)

    assert normalized is None
    assert "steps[1].depends_on references unknown step 'missing'" in errors


def test_render_second_level_skill_includes_workflow_app_metadata():
    normalized, errors = validate_workflow_plan(valid_plan())
    assert normalized is not None
    assert errors == []

    content = render_second_level_skill(
        normalized,
        "Research Summary App",
        "Research and summarize a topic.",
        "Produced a summary.",
    )

    assert "level: 2" in content
    assert "kind: workflow_app" in content
    assert "## Source Workflow Plan" in content


def test_second_level_skill_path_uses_workspace_second_level(tmp_path: Path):
    path = second_level_skill_path(tmp_path / "workspace", "Research Summary App")

    assert path == (
        tmp_path
        / "workspace"
        / "skills"
        / "second_level"
        / "research-summary-app"
        / "SKILL.md"
    )


def test_workflow_tool_render_returns_path_content_without_writing(tmp_path: Path):
    workspace = tmp_path / "workspace"
    tool = WorkflowTool(workspace=workspace)

    raw = asyncio.run(
        tool.execute(
            action="render_second_level_skill",
            plan=valid_plan(),
            name="Research Summary App",
            description="Research and summarize a topic.",
            result_summary="Produced a summary.",
        )
    )
    payload = json.loads(raw)

    assert payload["ok"] is True
    assert payload["path"].endswith("skills/second_level/research-summary-app/SKILL.md")
    assert "kind: workflow_app" in payload["content"]
    assert not Path(payload["path"]).exists()


def test_workflow_tool_plan_capabilities_returns_required_structure(tmp_path: Path):
    tool = WorkflowTool(workspace=tmp_path / "workspace")

    raw = asyncio.run(
        tool.execute(
            action="plan_capabilities",
            plan={
                "task": "Compare several local documents, identify conflicts, and produce a closure checklist.",
                "context": "Local markdown and text files are available in the workspace.",
            },
        )
    )
    payload = json.loads(raw)

    assert payload["ok"] is True
    assert payload["errors"] == []
    capability_plan = payload["plan"]
    assert set(capability_plan) >= {
        "task_type",
        "stages",
        "required_capabilities",
        "local_skill_queries",
        "tool_candidates",
        "reasoning_steps",
        "missing_inputs",
    }
    assert capability_plan["task_type"] == "multi_step_task"
    assert capability_plan["stages"]
    assert capability_plan["required_capabilities"]
    assert capability_plan["local_skill_queries"]
    assert "read_file" in capability_plan["tool_candidates"]


def test_workflow_tool_plan_capabilities_rejects_missing_task(tmp_path: Path):
    tool = WorkflowTool(workspace=tmp_path / "workspace")

    raw = asyncio.run(tool.execute(action="plan_capabilities", plan={"context": "notes only"}))
    payload = json.loads(raw)

    assert payload["ok"] is False
    assert payload["plan"] is None
    assert "plan.task or plan.goal is required" in payload["errors"]


def test_workflow_tool_schema_is_json_serializable(tmp_path: Path):
    tool = WorkflowTool(workspace=tmp_path / "workspace")

    json.dumps(tool.to_schema())


def test_workflow_tool_schema_includes_plan_capabilities(tmp_path: Path):
    tool = WorkflowTool(workspace=tmp_path / "workspace")

    schema = tool.to_schema()
    enum = schema["function"]["parameters"]["properties"]["action"]["enum"]

    assert "plan_capabilities" in enum


def test_lifecycle_docs_capture_capability_planning_and_clawhub_bounds():
    workflow_text = Path("skills/builtin/workflow-lifecycle/SKILL.md").read_text(
        encoding="utf-8"
    )
    skill_text = Path("skills/builtin/skill-lifecycle/SKILL.md").read_text(
        encoding="utf-8"
    )

    assert "assets.search" in workflow_text
    assert "workflow.plan_capabilities" in workflow_text
    assert "local skills" in workflow_text
    assert "local tools" in workflow_text
    assert "skill-lifecycle" in workflow_text
    assert "workflow.validate_plan" in workflow_text
    assert (
        workflow_text.index("assets.search")
        < workflow_text.index("workflow.plan_capabilities")
        < workflow_text.index("local skills")
    )

    assert "bounded/focused ClawHub search" in skill_text
    assert "Usually run 1-3 searches" in skill_text
    assert "maximum 5 searches" in skill_text
    assert "ask the user whether to install" in skill_text
    assert "Ask whether to create a first-level skill if no candidate works" in skill_text


def test_run_tracking_hook_records_workflow_planned(tmp_path: Path):
    run_store = RunStore(tmp_path / "runs.json")
    trace_store = TraceStore(tmp_path / "trace.jsonl")
    hook = RunTrackingHook(run_store=run_store, trace_store=trace_store)
    tool = WorkflowTool(workspace=tmp_path / "workspace")
    result = asyncio.run(tool.execute(action="validate_plan", plan=valid_plan()))
    context = make_context(
        tool_calls=[
            ToolCallRequest(
                id="call_1",
                name="workflow",
                arguments={"action": "validate_plan", "plan": valid_plan()},
            )
        ],
        tool_results=[result],
        tool_events=[{"name": "workflow", "status": "ok", "detail": result[:80]}],
    )

    asyncio.run(hook.before_execute_tools(context))
    asyncio.run(hook.after_iteration(context))

    assert hook.run_id is not None
    events = trace_store.list_for_run(hook.run_id)
    planned = [event for event in events if event.type == "workflow_planned"]
    assert len(planned) == 1
    assert planned[0].data["title"] == "Research and summarize"
    assert planned[0].data["goal"] == "Research a topic and produce a concise summary."
    assert len(planned[0].data["steps"]) == 2


def test_run_tracking_hook_records_workflow_app_rendered(tmp_path: Path):
    run_store = RunStore(tmp_path / "runs.json")
    trace_store = TraceStore(tmp_path / "trace.jsonl")
    hook = RunTrackingHook(run_store=run_store, trace_store=trace_store)
    tool = WorkflowTool(workspace=tmp_path / "workspace")
    result = asyncio.run(
        tool.execute(
            action="render_second_level_skill",
            plan=valid_plan(),
            name="Research Summary App",
            description="Research and summarize a topic.",
            result_summary="Produced a summary.",
        )
    )
    context = make_context(
        tool_calls=[
            ToolCallRequest(
                id="call_1",
                name="workflow",
                arguments={
                    "action": "render_second_level_skill",
                    "plan": valid_plan(),
                    "name": "Research Summary App",
                    "description": "Research and summarize a topic.",
                    "result_summary": "Produced a summary.",
                },
            )
        ],
        tool_results=[result],
        tool_events=[{"name": "workflow", "status": "ok", "detail": result[:80]}],
    )

    asyncio.run(hook.before_execute_tools(context))
    asyncio.run(hook.after_iteration(context))

    assert hook.run_id is not None
    events = trace_store.list_for_run(hook.run_id)
    rendered = [event for event in events if event.type == "workflow_app_rendered"]
    assert len(rendered) == 1
    assert rendered[0].data["name"] == "Research Summary App"
    assert rendered[0].data["path"].endswith("skills/second_level/research-summary-app/SKILL.md")
    assert rendered[0].data["level"] == 2
    assert rendered[0].data["kind"] == "workflow_app"
