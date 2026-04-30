from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

from aiohttp.test_utils import make_mocked_request

from uniflo.agent.context import ContextBuilder
from uniflo.agent.hook import AgentHookContext
from uniflo.assets.hook import ApplicationAssetHook
from uniflo.assets.service import AssetService
from uniflo.assets.store import AssetStore
from uniflo.api.server import create_app, handle_get_asset, handle_list_assets
from uniflo.providers.base import ToolCallRequest
from uniflo.trace.store import TraceStore


def tool_call(name: str, arguments: dict, call_id: str = "call_1") -> ToolCallRequest:
    return ToolCallRequest(id=call_id, name=name, arguments=arguments)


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
