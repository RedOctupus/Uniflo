from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

from aiohttp.test_utils import make_mocked_request

from uniflo.agent.context import ContextBuilder
from uniflo.agent.hook import AgentHookContext
from uniflo.agent.loop import AgentLoop
from uniflo.agent.runner import AgentRunner, AgentRunSpec
from uniflo.agent.tools.assets import AssetsTool
from uniflo.agent.tools.filesystem import ListDirTool, ReadFileTool
from uniflo.agent.tools.registry import ToolRegistry
from uniflo.agent.tools.search import GrepTool
from uniflo.agent.tools.workflow import WorkflowTool
from uniflo.assets.hook import ApplicationAssetHook
from uniflo.assets.service import AssetService
from uniflo.assets.store import AssetStore
from uniflo.api.server import create_app, handle_get_asset, handle_list_assets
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


class ScriptedProvider(LLMProvider):
    def __init__(self, responses: list[LLMResponse]) -> None:
        super().__init__()
        self.responses = list(responses)
        self.requests: list[list[dict]] = []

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
        self.requests.append(messages)
        if not self.responses:
            return LLMResponse(content="done")
        return self.responses.pop(0)

    def get_default_model(self) -> str:
        return "fake"


def tool_call(name: str, arguments: dict, call_id: str = "call_1") -> ToolCallRequest:
    return ToolCallRequest(id=call_id, name=name, arguments=arguments)


def tool_response(*tool_calls: ToolCallRequest) -> LLMResponse:
    return LLMResponse(content="", tool_calls=list(tool_calls), finish_reason="tool_calls")


def runner_registry(workspace: Path) -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(AssetsTool(workspace=workspace))
    registry.register(WorkflowTool(workspace=workspace))
    registry.register(ReadFileTool(workspace=workspace, allowed_dir=workspace))
    registry.register(ListDirTool(workspace=workspace, allowed_dir=workspace))
    registry.register(GrepTool(workspace=workspace, allowed_dir=workspace))
    return registry


def make_context(
    *,
    tool_calls: list[ToolCallRequest],
    tool_events: list[dict[str, str]],
    tool_results: list[object] | None = None,
) -> AgentHookContext:
    return AgentHookContext(
        iteration=0,
        messages=[{"role": "user", "content": "save this for later"}],
        tool_calls=tool_calls,
        tool_results=tool_results or [],
        tool_events=tool_events,
    )


def make_hook(
    tmp_path: Path,
    *,
    run_id: str = "run_test",
    service: AssetService | None = None,
) -> tuple[ApplicationAssetHook, TraceStore, AssetStore]:
    workspace = tmp_path / "workspace"
    trace_store = TraceStore(workspace / "trace" / "events.jsonl")
    asset_store = AssetStore(workspace / "assets" / "assets.json")
    hook = ApplicationAssetHook(
        workspace=workspace,
        trace_store=trace_store,
        asset_service=service or AssetService(asset_store),
        run_id_getter=lambda: run_id,
    )
    return hook, trace_store, asset_store


def create_asset(
    store: AssetStore,
    *,
    title: str,
    description: str | None = None,
    path: str | None = None,
    source_run_id: str = "run_1",
    source_trace_event_id: str = "evt_1",
    metadata: dict | None = None,
):
    return store.create(
        type="application",
        title=title,
        description=description,
        path=path or f"skills/second_level/{title}/SKILL.md",
        source_run_id=source_run_id,
        source_trace_event_id=source_trace_event_id,
        metadata=metadata or {"kind": "workflow_app", "level": 2},
    )


def test_asset_store_creates_reads_and_lists_assets(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")

    record = store.create(
        type="application",
        title="family-day-trip-planner",
        description=None,
        path="skills/second_level/family-day-trip-planner/SKILL.md",
        source_run_id="run_1",
        source_trace_event_id="evt_1",
        metadata={"kind": "workflow_app", "level": 2},
    )

    assert store.get(record.id) == record
    assert store.list() == [record]
    assert store.find_by_path_and_source_run(
        path="skills/second_level/family-day-trip-planner/SKILL.md",
        source_run_id="run_1",
    ) == record


def test_application_asset_hook_creates_asset_after_render_and_second_level_write(tmp_path: Path):
    hook, trace_store, asset_store = make_hook(tmp_path, run_id="run_1")
    rendered = trace_store.append(
        "run_1",
        "workflow_app_rendered",
        {
            "name": "family-day-trip-planner",
            "path": str(tmp_path / "workspace" / "skills" / "second_level" / "family-day-trip-planner" / "SKILL.md"),
            "level": 2,
            "kind": "workflow_app",
        },
    )
    context = make_context(
        tool_calls=[
            tool_call(
                "write_file",
                {"path": "skills/second_level/family-day-trip-planner/SKILL.md", "content": "# App"},
            )
        ],
        tool_events=[{"name": "write_file", "status": "ok", "detail": "wrote"}],
        tool_results=["Successfully wrote 5 characters"],
    )

    asyncio.run(hook.after_iteration(context))

    records = asset_store.list()
    assert len(records) == 1
    asset = records[0]
    assert asset.type == "application"
    assert asset.title == "family-day-trip-planner"
    assert asset.path == "skills/second_level/family-day-trip-planner/SKILL.md"
    assert asset.source_run_id == "run_1"
    assert asset.source_trace_event_id == rendered.id
    assert asset.metadata["kind"] == "workflow_app"
    assert asset.metadata["level"] == 2


def test_application_asset_hook_ignores_second_level_write_without_render(tmp_path: Path):
    hook, _trace_store, asset_store = make_hook(tmp_path, run_id="run_1")
    context = make_context(
        tool_calls=[
            tool_call(
                "write_file",
                {"path": "skills/second_level/family-day-trip-planner/SKILL.md", "content": "# App"},
            )
        ],
        tool_events=[{"name": "write_file", "status": "ok", "detail": "wrote"}],
    )

    asyncio.run(hook.after_iteration(context))

    assert asset_store.list() == []


def test_application_asset_hook_ignores_ordinary_write_file(tmp_path: Path):
    hook, trace_store, asset_store = make_hook(tmp_path, run_id="run_1")
    trace_store.append("run_1", "workflow_app_rendered", {"name": "app"})
    context = make_context(
        tool_calls=[tool_call("write_file", {"path": "notes.txt", "content": "hello"})],
        tool_events=[{"name": "write_file", "status": "ok", "detail": "wrote"}],
    )

    asyncio.run(hook.after_iteration(context))

    assert asset_store.list() == []


def test_application_asset_hook_deduplicates_same_path_and_run(tmp_path: Path):
    hook, trace_store, asset_store = make_hook(tmp_path, run_id="run_1")
    trace_store.append("run_1", "workflow_app_rendered", {"name": "app"})
    context = make_context(
        tool_calls=[
            tool_call(
                "write_file",
                {"path": "skills/second_level/family-day-trip-planner/SKILL.md", "content": "# App"},
            )
        ],
        tool_events=[{"name": "write_file", "status": "ok", "detail": "wrote"}],
    )

    asyncio.run(hook.after_iteration(context))
    asyncio.run(hook.after_iteration(context))

    assert len(asset_store.list()) == 1


def test_application_asset_hook_service_failure_does_not_propagate(tmp_path: Path):
    class FailingService:
        def create_application_asset(self, **kwargs):
            raise RuntimeError("store is unavailable")

    hook, trace_store, _asset_store = make_hook(
        tmp_path,
        run_id="run_1",
        service=FailingService(),  # type: ignore[arg-type]
    )
    trace_store.append("run_1", "workflow_app_rendered", {"name": "app"})
    context = make_context(
        tool_calls=[
            tool_call(
                "write_file",
                {"path": "skills/second_level/family-day-trip-planner/SKILL.md", "content": "# App"},
            )
        ],
        tool_events=[{"name": "write_file", "status": "ok", "detail": "wrote"}],
    )

    asyncio.run(hook.after_iteration(context))


def test_asset_service_summary_empty_without_assets(tmp_path: Path):
    service = AssetService(AssetStore(tmp_path / "assets.json"))

    assert service.build_summary() == ""


def test_asset_service_summary_includes_application_directory_fields(tmp_path: Path):
    workspace = tmp_path / "workspace"
    skill_path = workspace / "skills" / "second_level" / "family-volunteer-planner" / "SKILL.md"
    skill_path.parent.mkdir(parents=True)
    skill_path.write_text("SECRET FULL SKILL BODY SHOULD NOT APPEAR", encoding="utf-8")
    store = AssetStore(workspace / "assets" / "assets.json")
    store.create(
        type="application",
        title="family-volunteer-planner",
        description="Plans parent volunteer events.",
        path="skills/second_level/family-volunteer-planner/SKILL.md",
        source_run_id="run_1",
        source_trace_event_id="evt_1",
        metadata={"kind": "workflow_app", "level": 2},
    )

    summary = AssetService(store).build_summary()

    assert "type=application" in summary
    assert "title=family-volunteer-planner" in summary
    assert "description=Plans parent volunteer events." in summary
    assert "path=skills/second_level/family-volunteer-planner/SKILL.md" in summary
    assert "kind=workflow_app" in summary
    assert "updated_at=" in summary
    assert "SECRET FULL SKILL BODY SHOULD NOT APPEAR" not in summary


def test_asset_service_summary_limit_applies(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")
    for index in range(3):
        store.create(
            type="application",
            title=f"app-{index}",
            description=None,
            path=f"skills/second_level/app-{index}/SKILL.md",
            source_run_id=f"run_{index}",
            source_trace_event_id=f"evt_{index}",
            metadata={"kind": "workflow_app"},
        )

    summary = AssetService(store).build_summary(limit=2)

    assert len(summary.splitlines()) == 2


def test_asset_service_summary_ignores_bad_assets_json(tmp_path: Path):
    assets_path = tmp_path / "assets.json"
    assets_path.write_text("{bad json", encoding="utf-8")

    assert AssetService(AssetStore(assets_path)).build_summary() == ""


def test_asset_service_search_matches_title(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")
    asset = create_asset(store, title="parent-volunteer-planner")

    results = AssetService(store).search("parent volunteer", type="application")

    assert results[0]["id"] == asset.id
    assert results[0]["score"] > 0


def test_asset_service_search_matches_description(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")
    asset = create_asset(
        store,
        title="school-helper",
        description="Plans classroom event signups and parent volunteer schedules.",
    )

    results = AssetService(store).search("classroom signups")

    assert results[0]["id"] == asset.id


def test_asset_service_search_matches_path(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")
    asset = create_asset(
        store,
        title="activity-app",
        path="skills/second_level/field-trip-coordinator/SKILL.md",
    )

    results = AssetService(store).search("field trip coordinator")

    assert results[0]["id"] == asset.id


def test_asset_service_search_matches_metadata(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")
    asset = create_asset(store, title="saved-app", metadata={"kind": "workflow_app", "level": 2})

    results = AssetService(store).search("workflow_app")

    assert results[0]["id"] == asset.id


def test_asset_service_search_filters_type(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")
    create_asset(store, title="parent-volunteer-planner")

    assert AssetService(store).search("parent", type="first_level_skill") == []


def test_asset_service_search_limit_applies(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")
    for index in range(3):
        create_asset(store, title=f"parent-volunteer-{index}")

    results = AssetService(store).search("parent volunteer", limit=2)

    assert len(results) == 2


def test_asset_service_search_empty_query_returns_empty(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")
    create_asset(store, title="parent-volunteer-planner")

    assert AssetService(store).search("   ") == []


def test_asset_service_get_returns_record_summary(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")
    asset = create_asset(store, title="parent-volunteer-planner")

    result = AssetService(store).get(asset.id)

    assert result is not None
    assert result["id"] == asset.id
    assert result["title"] == "parent-volunteer-planner"
    assert "score" not in result


def test_asset_service_list_returns_record_summaries(tmp_path: Path):
    store = AssetStore(tmp_path / "assets.json")
    create_asset(store, title="first")
    create_asset(store, title="second")

    results = AssetService(store).list(type="application", limit=1)

    assert len(results) == 1
    assert results[0]["type"] == "application"


def test_asset_service_search_get_list_ignore_bad_assets_json(tmp_path: Path):
    assets_path = tmp_path / "assets.json"
    assets_path.write_text("{bad json", encoding="utf-8")
    service = AssetService(AssetStore(assets_path))

    assert service.search("anything") == []
    assert service.get("asset_missing") is None
    assert service.list() == []


def test_assets_tool_search_returns_json_ok(tmp_path: Path):
    workspace = tmp_path / "workspace"
    store = AssetStore(workspace / "assets" / "assets.json")
    create_asset(store, title="parent-volunteer-planner")
    tool = AssetsTool(workspace=workspace)

    raw = asyncio.run(tool.execute(action="search", query="parent volunteer", type="application", limit=5))
    payload = json.loads(raw)

    assert payload["ok"] is True
    assert payload["errors"] == []
    assert payload["data"][0]["title"] == "parent-volunteer-planner"


def test_assets_tool_get_returns_json_ok(tmp_path: Path):
    workspace = tmp_path / "workspace"
    store = AssetStore(workspace / "assets" / "assets.json")
    asset = create_asset(store, title="parent-volunteer-planner")
    tool = AssetsTool(workspace=workspace)

    raw = asyncio.run(tool.execute(action="get", asset_id=asset.id))
    payload = json.loads(raw)

    assert payload["ok"] is True
    assert payload["data"]["id"] == asset.id


def test_assets_tool_list_returns_json_ok(tmp_path: Path):
    workspace = tmp_path / "workspace"
    store = AssetStore(workspace / "assets" / "assets.json")
    create_asset(store, title="parent-volunteer-planner")
    tool = AssetsTool(workspace=workspace)

    raw = asyncio.run(tool.execute(action="list", type="application", limit=10))
    payload = json.loads(raw)

    assert payload["ok"] is True
    assert payload["data"][0]["title"] == "parent-volunteer-planner"


def test_assets_tool_unknown_action_returns_json_error(tmp_path: Path):
    tool = AssetsTool(workspace=tmp_path / "workspace")

    raw = asyncio.run(tool.execute(action="delete"))
    payload = json.loads(raw)

    assert payload["ok"] is False
    assert "unknown action" in payload["errors"][0]


def test_assets_tool_does_not_modify_assets_json(tmp_path: Path):
    workspace = tmp_path / "workspace"
    assets_path = workspace / "assets" / "assets.json"
    store = AssetStore(assets_path)
    asset = create_asset(store, title="parent-volunteer-planner")
    before = assets_path.read_bytes()
    tool = AssetsTool(workspace=workspace)

    asyncio.run(tool.execute(action="search", query="parent"))
    asyncio.run(tool.execute(action="get", asset_id=asset.id))
    asyncio.run(tool.execute(action="list"))

    assert assets_path.read_bytes() == before


def test_agent_runner_prioritizes_asset_search_over_batched_tool_calls():
    asset_search = tool_call("assets", {"action": "search", "query": "family trip"}, "asset_1")
    weather = tool_call("read_file", {"path": "skills/builtin/weather/SKILL.md"}, "read_1")

    prioritized, guard = AgentRunner._prioritize_asset_search([weather, asset_search])

    assert prioritized == [asset_search]
    assert guard["type"] == "asset_search_prioritized"
    assert guard["deferred_tool_count"] == 1
    assert guard["deferred_tool_names"] == ["read_file"]


def test_agent_runner_leaves_non_asset_batches_unchanged():
    first = tool_call("read_file", {"path": "a"}, "read_1")
    second = tool_call("web_search", {"query": "a"}, "search_1")

    prioritized, guard = AgentRunner._prioritize_asset_search([first, second])

    assert prioritized == [first, second]
    assert guard == {}


def test_agent_runner_forces_asset_search_before_complex_read_batch(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    provider = ScriptedProvider([
        tool_response(
            tool_call("read_file", {"path": "project-notes.md"}, "read_1"),
            tool_call("read_file", {"path": "roadmap.md"}, "read_2"),
        ),
        LLMResponse(content="done"),
    ])
    trace_store = TraceStore(tmp_path / "trace" / "events.jsonl")
    hook = RunTrackingHook(
        run_store=RunStore(tmp_path / "runs" / "runs.json"),
        trace_store=trace_store,
    )

    result = asyncio.run(AgentRunner(provider).run(AgentRunSpec(
        initial_messages=[{"role": "user", "content": "review project-notes and roadmap"}],
        tools=runner_registry(workspace),
        model="fake",
        max_iterations=2,
        max_tool_result_chars=2000,
        hook=hook,
        workspace=workspace,
    )))

    assert result.tools_used == ["assets"]
    assert hook.run_id is not None
    events = trace_store.list_for_run(hook.run_id)
    planned = [event for event in events if event.type == "tool_calls_planned"]
    assert [item["name"] for item in planned[0].data["tool_calls"]] == ["assets"]
    assert planned[0].data["tool_calls"][0]["arguments"]["type"] == "application"
    guard = [event for event in events if event.type == "asset_search_prioritized"][0]
    assert guard.data["guard_kind"] == "forced_asset_search"
    assert guard.data["deferred_tool_names"] == ["read_file", "read_file"]


def test_agent_runner_forces_capability_plan_after_empty_asset_search(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    provider = ScriptedProvider([
        tool_response(tool_call("assets", {"action": "search", "query": "p3.3", "type": "application"}, "asset_1")),
        tool_response(
            tool_call("read_file", {"path": "project-notes.md"}, "read_1"),
            tool_call("list_dir", {"path": "."}, "list_1"),
            tool_call("grep", {"pattern": "P3.3", "path": "."}, "grep_1"),
        ),
        LLMResponse(content="done"),
    ])
    trace_store = TraceStore(tmp_path / "trace" / "events.jsonl")
    hook = RunTrackingHook(
        run_store=RunStore(tmp_path / "runs" / "runs.json"),
        trace_store=trace_store,
    )

    result = asyncio.run(AgentRunner(provider).run(AgentRunSpec(
        initial_messages=[{"role": "user", "content": "审查 P3.3 规划和任务"}],
        tools=runner_registry(workspace),
        model="fake",
        max_iterations=3,
        max_tool_result_chars=2000,
        hook=hook,
        workspace=workspace,
    )))

    assert result.tools_used == ["assets", "workflow"]
    assert hook.run_id is not None
    events = trace_store.list_for_run(hook.run_id)
    planned = [event for event in events if event.type == "tool_calls_planned"]
    assert [[item["name"] for item in event.data["tool_calls"]] for event in planned] == [
        ["assets"],
        ["workflow"],
    ]
    workflow_args = planned[1].data["tool_calls"][0]["arguments"]
    assert workflow_args["action"] == "plan_capabilities"
    assert workflow_args["plan"]["task"] == "审查 P3.3 规划和任务"
    guards = [event for event in events if event.type == "asset_search_prioritized"]
    assert guards[-1].data["guard_kind"] == "forced_capability_plan"
    assert guards[-1].data["deferred_tool_names"] == ["read_file", "list_dir", "grep"]


def test_agent_runner_keeps_guarded_tool_rounds_in_one_run(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "project-notes.md").write_text("P3.3 notes\n", encoding="utf-8")
    provider = ScriptedProvider([
        tool_response(
            tool_call("read_file", {"path": "project-notes.md"}, "read_1"),
            tool_call("read_file", {"path": "roadmap.md"}, "read_2"),
        ),
        tool_response(tool_call("read_file", {"path": "project-notes.md"}, "read_3")),
        tool_response(tool_call("read_file", {"path": "project-notes.md"}, "read_4")),
        LLMResponse(content="done"),
    ])
    run_store = RunStore(tmp_path / "runs" / "runs.json")
    trace_store = TraceStore(tmp_path / "trace" / "events.jsonl")
    hook = RunTrackingHook(run_store=run_store, trace_store=trace_store)

    asyncio.run(AgentRunner(provider).run(AgentRunSpec(
        initial_messages=[{"role": "user", "content": "审查 project-notes、roadmap 和 tasks"}],
        tools=runner_registry(workspace),
        model="fake",
        max_iterations=4,
        max_tool_result_chars=2000,
        hook=hook,
        workspace=workspace,
    )))

    assert hook.run_id is not None
    assert [record.id for record in run_store.list()] == [hook.run_id]
    events = trace_store.list_for_run(hook.run_id)
    planned = [event for event in events if event.type == "tool_calls_planned"]
    assert [[item["name"] for item in event.data["tool_calls"]] for event in planned] == [
        ["assets"],
        ["workflow"],
        ["read_file"],
    ]


def test_agent_runner_plain_chat_creates_no_run(tmp_path: Path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    run_store = RunStore(tmp_path / "runs" / "runs.json")
    hook = RunTrackingHook(
        run_store=run_store,
        trace_store=TraceStore(tmp_path / "trace" / "events.jsonl"),
    )
    provider = ScriptedProvider([LLMResponse(content="plain answer")])

    result = asyncio.run(AgentRunner(provider).run(AgentRunSpec(
        initial_messages=[{"role": "user", "content": "hello"}],
        tools=runner_registry(workspace),
        model="fake",
        max_iterations=1,
        max_tool_result_chars=2000,
        hook=hook,
        workspace=workspace,
    )))

    assert result.final_content == "plain answer"
    assert hook.run_id is None
    assert run_store.list() == []


def test_agent_runner_does_not_force_capability_plan_after_asset_hit(tmp_path: Path):
    workspace = tmp_path / "workspace"
    skill_path = workspace / "skills" / "second_level" / "p33-reviewer" / "SKILL.md"
    skill_path.parent.mkdir(parents=True)
    skill_path.write_text("# P3.3 Reviewer\n", encoding="utf-8")
    create_asset(
        AssetStore(workspace / "assets" / "assets.json"),
        title="p33-reviewer",
        path="skills/second_level/p33-reviewer/SKILL.md",
    )
    provider = ScriptedProvider([
        tool_response(tool_call("assets", {"action": "search", "query": "p33 reviewer", "type": "application"}, "asset_1")),
        tool_response(tool_call("read_file", {"path": "skills/second_level/p33-reviewer/SKILL.md"}, "read_1")),
        LLMResponse(content="done"),
    ])
    trace_store = TraceStore(tmp_path / "trace" / "events.jsonl")
    hook = RunTrackingHook(
        run_store=RunStore(tmp_path / "runs" / "runs.json"),
        trace_store=trace_store,
    )

    result = asyncio.run(AgentRunner(provider).run(AgentRunSpec(
        initial_messages=[{"role": "user", "content": "use the P3.3 reviewer application"}],
        tools=runner_registry(workspace),
        model="fake",
        max_iterations=3,
        max_tool_result_chars=2000,
        hook=hook,
        workspace=workspace,
    )))

    assert result.tools_used == ["assets", "read_file"]
    assert hook.run_id is not None
    events = trace_store.list_for_run(hook.run_id)
    planned = [event for event in events if event.type == "tool_calls_planned"]
    assert [[item["name"] for item in event.data["tool_calls"]] for event in planned] == [
        ["assets"],
        ["read_file"],
    ]


def test_run_tracking_hook_records_asset_search_prioritized(tmp_path: Path):
    trace_store = TraceStore(tmp_path / "trace" / "events.jsonl")
    hook = RunTrackingHook(
        run_store=RunStore(tmp_path / "runs" / "runs.json"),
        trace_store=trace_store,
    )
    context = AgentHookContext(
        iteration=0,
        messages=[{"role": "user", "content": "plan a family day trip"}],
        tool_calls=[tool_call("assets", {"action": "search", "query": "family trip"})],
        tool_call_guard={
            "type": "asset_search_prioritized",
            "deferred_tool_count": 2,
            "deferred_tool_names": ["read_file", "web_search"],
        },
    )

    asyncio.run(hook.before_execute_tools(context))

    events = trace_store.list_for_run(hook.run_id or "")
    assert [event.type for event in events] == [
        "run_created",
        "asset_search_prioritized",
        "tool_calls_planned",
    ]
    prioritized = events[1]
    assert prioritized.data["guard_kind"] is None
    assert prioritized.data["deferred_tool_count"] == 2
    assert prioritized.data["deferred_tool_names"] == ["read_file", "web_search"]
    planned = events[2]
    assert [item["name"] for item in planned.data["tool_calls"]] == ["assets"]


def test_agent_loop_registers_assets_tool(tmp_path: Path):
    loop = AgentLoop(
        bus=MessageBus(),
        provider=FakeProvider(),
        workspace=tmp_path / "workspace",
    )

    assert loop.tools.has("assets")


def test_workflow_lifecycle_documents_asset_search_and_description_strategy():
    text = Path("skills/builtin/workflow-lifecycle/SKILL.md").read_text(encoding="utf-8")

    assert "assets.search" in text
    assert "search-friendly description" in text
    assert "workflow.validate_plan" in text
    assert "skill-lifecycle" in text


def test_context_builder_omits_user_assets_section_when_empty(tmp_path: Path):
    prompt = ContextBuilder(tmp_path / "workspace").build_system_prompt()

    assert "# User Assets" not in prompt


def test_context_builder_injects_user_assets_after_skills_before_history(tmp_path: Path):
    workspace = tmp_path / "workspace"
    store = AssetStore(workspace / "assets" / "assets.json")
    store.create(
        type="application",
        title="family-volunteer-planner",
        description=None,
        path="skills/second_level/family-volunteer-planner/SKILL.md",
        source_run_id="run_1",
        source_trace_event_id="evt_1",
        metadata={"kind": "workflow_app"},
    )
    builder = ContextBuilder(workspace)
    builder.memory.append_history("Previous planning preference.")

    prompt = builder.build_system_prompt()

    assert "# User Assets" in prompt
    assert "title=family-volunteer-planner" in prompt
    assert "first use read_file on its SKILL.md path" in prompt
    assert prompt.index("# Skills") < prompt.index("# User Assets")
    assert prompt.index("# User Assets") < prompt.index("# Recent History")


def test_context_builder_ignores_bad_assets_json(tmp_path: Path):
    workspace = tmp_path / "workspace"
    assets_path = workspace / "assets" / "assets.json"
    assets_path.parent.mkdir(parents=True)
    assets_path.write_text("{bad json", encoding="utf-8")

    prompt = ContextBuilder(workspace).build_system_prompt()

    assert "# User Assets" not in prompt
    assert "## Runtime" in prompt


def test_get_api_assets_lists_assets(tmp_path: Path):
    workspace = tmp_path / "workspace"
    app = create_app(SimpleNamespace(workspace=workspace))
    record = app["asset_store"].create(
        type="application",
        title="family-day-trip-planner",
        description=None,
        path="skills/second_level/family-day-trip-planner/SKILL.md",
        source_run_id="run_1",
        source_trace_event_id="evt_1",
        metadata={"kind": "workflow_app", "level": 2},
    )
    request = make_mocked_request("GET", "/api/assets", app=app)

    response = asyncio.run(handle_list_assets(request))
    body = json.loads(response.body.decode("utf-8"))

    assert response.status == 200
    assert body["data"][0]["id"] == record.id


def test_get_api_asset_reads_asset(tmp_path: Path):
    workspace = tmp_path / "workspace"
    app = create_app(SimpleNamespace(workspace=workspace))
    record = app["asset_store"].create(
        type="application",
        title="family-day-trip-planner",
        description=None,
        path="skills/second_level/family-day-trip-planner/SKILL.md",
        source_run_id="run_1",
        source_trace_event_id="evt_1",
        metadata={"kind": "workflow_app", "level": 2},
    )
    request = make_mocked_request(
        "GET",
        f"/api/assets/{record.id}",
        match_info={"asset_id": record.id},
        app=app,
    )

    response = asyncio.run(handle_get_asset(request))
    body = json.loads(response.body.decode("utf-8"))

    assert response.status == 200
    assert body["id"] == record.id
    assert body["metadata"]["kind"] == "workflow_app"
