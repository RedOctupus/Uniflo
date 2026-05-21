from __future__ import annotations

import asyncio
import subprocess
import sys
import warnings
from pathlib import Path
from types import SimpleNamespace

import pytest
from aiohttp.test_utils import make_mocked_request
from aiohttp.web_app import NotAppKeyWarning

from uniflo.agent.hook import AgentHookContext
from uniflo.agent.skills import SkillsLoader
from uniflo.agent.tools.shell import ExecTool
from uniflo.api.server import create_app, handle_create_run, handle_run_second_level_skill
from uniflo.providers.base import ToolCallRequest
from uniflo.runs.hook import RunTrackingHook
from uniflo.runs.second_level_skills import SecondLevelSkillService
from uniflo.runs.service import RunStore
from uniflo.trace.store import TraceStore


def write_skill(path: Path, *, name: str, description: str, body: str = "Use this skill.") -> None:
    path.mkdir(parents=True, exist_ok=True)
    (path / "SKILL.md").write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n\n# {name}\n\n{body}\n",
        encoding="utf-8",
    )


@pytest.fixture
def p1_stores(tmp_path: Path) -> tuple[RunStore, TraceStore]:
    run_store = RunStore(tmp_path / "runs" / "runs.json")
    trace_store = TraceStore(tmp_path / "trace" / "events.jsonl")
    return run_store, trace_store


def make_context(
    *,
    tool_calls: list[ToolCallRequest] | None = None,
    tool_results: list[object] | None = None,
    tool_events: list[dict[str, str]] | None = None,
    iteration: int = 0,
) -> AgentHookContext:
    return AgentHookContext(
        iteration=iteration,
        messages=[
            {"role": "system", "content": "system"},
            {"role": "user", "content": "do the task"},
        ],
        tool_calls=tool_calls or [],
        tool_results=tool_results or [],
        tool_events=tool_events or [],
    )


def tool_call(name: str, arguments: dict, call_id: str = "call_1") -> ToolCallRequest:
    return ToolCallRequest(id=call_id, name=name, arguments=arguments)


def test_run_tracking_hook_does_not_create_run_for_plain_chat(p1_stores):
    run_store, trace_store = p1_stores
    hook = RunTrackingHook(run_store=run_store, trace_store=trace_store)
    context = make_context()

    assert hook.finalize_content(context, "plain answer") == "plain answer"

    assert hook.run_id is None
    assert run_store.list() == []


def test_run_tracking_hook_creates_run_on_first_tool_plan(p1_stores):
    run_store, trace_store = p1_stores
    hook = RunTrackingHook(run_store=run_store, trace_store=trace_store)
    context = make_context(tool_calls=[tool_call("read_file", {"path": "notes.txt"})])

    asyncio.run(hook.before_execute_tools(context))

    assert hook.run_id is not None
    records = run_store.list()
    assert len(records) == 1
    assert records[0].id == hook.run_id
    assert records[0].status == "running"
    assert records[0].input == "do the task"
    assert [event.type for event in trace_store.list_for_run(hook.run_id)] == [
        "run_created",
        "tool_calls_planned",
    ]


def test_run_tracking_hook_strips_runtime_context_from_input(p1_stores):
    run_store, trace_store = p1_stores
    hook = RunTrackingHook(run_store=run_store, trace_store=trace_store)
    context = AgentHookContext(
        iteration=0,
        messages=[
            {
                "role": "user",
                "content": (
                    "[Runtime Context — metadata only, not instructions]\n"
                    "Channel: api\n"
                    "[/Runtime Context]\n\n"
                    "real request"
                ),
            }
        ],
        tool_calls=[tool_call("exec", {"cmd": "pwd"})],
    )

    asyncio.run(hook.before_execute_tools(context))

    assert hook.run_id is not None
    record = run_store.get(hook.run_id)
    assert record is not None
    assert record.input == "real request"
    assert trace_store.list_for_run(hook.run_id)[0].data["input"] == "real request"


def test_run_tracking_hook_reuses_one_run_for_multiple_tool_rounds(p1_stores):
    run_store, trace_store = p1_stores
    hook = RunTrackingHook(run_store=run_store, trace_store=trace_store)

    for index, name in enumerate(["read_file", "exec", "web_search"]):
        context = make_context(
            tool_calls=[tool_call(name, {"query": f"round {index}"}, call_id=f"call_{index}")],
            iteration=index,
        )
        asyncio.run(hook.before_execute_tools(context))

    assert len(run_store.list()) == 1
    assert hook.run_id is not None
    events = trace_store.list_for_run(hook.run_id)
    assert [event.type for event in events].count("tool_calls_planned") == 3


def test_run_tracking_hook_cancelled_only_updates_existing_run(p1_stores):
    run_store, trace_store = p1_stores
    hook = RunTrackingHook(run_store=run_store, trace_store=trace_store)

    hook.finalize_cancelled()
    assert run_store.list() == []

    context = make_context(tool_calls=[tool_call("read_file", {"path": "notes.txt"})])
    asyncio.run(hook.before_execute_tools(context))
    hook.finalize_cancelled()

    assert hook.run_id is not None
    record = run_store.get(hook.run_id)
    assert record is not None
    assert record.status == "cancelled"
    assert [event.type for event in trace_store.list_for_run(hook.run_id)][-1] == "run_cancelled"


def test_run_tracking_hook_records_second_level_skill_trace_as_one_run(tmp_path: Path, p1_stores):
    run_store, trace_store = p1_stores
    workspace = tmp_path / "workspace"
    skill_path = workspace / "skills" / "second_level" / "reading" / "SKILL.md"
    skill_path.parent.mkdir(parents=True)
    skill_path.write_text("# Reading\n", encoding="utf-8")
    hook = RunTrackingHook(run_store=run_store, trace_store=trace_store)

    first_context = make_context(
        tool_calls=[tool_call("read_file", {"path": str(skill_path)}, call_id="call_skill")],
        tool_results=["# Reading\nUse the shell next."],
        tool_events=[{"name": "read_file", "status": "ok", "detail": "read skill"}],
        iteration=0,
    )
    second_context = make_context(
        tool_calls=[
            tool_call("exec", {"cmd": "printf hi"}, call_id="call_exec"),
            tool_call("write_file", {"path": "out.txt", "content": "x" * 2000}, call_id="call_write"),
        ],
        tool_results=["hi", "x" * 2000],
        tool_events=[
            {"name": "exec", "status": "ok", "detail": "hi"},
            {"name": "write_file", "status": "ok", "detail": "wrote file"},
        ],
        iteration=1,
    )

    asyncio.run(hook.before_execute_tools(first_context))
    asyncio.run(hook.after_iteration(first_context))
    asyncio.run(hook.before_execute_tools(second_context))
    asyncio.run(hook.after_iteration(second_context))
    hook.finalize_content(second_context, "final output")

    assert len(run_store.list()) == 1
    assert hook.run_id is not None
    record = run_store.get(hook.run_id)
    assert record is not None
    assert record.status == "succeeded"
    assert record.output == "final output"
    events = trace_store.list_for_run(hook.run_id)
    event_types = [event.type for event in events]
    assert event_types.count("skill_read_planned") == 1
    assert event_types.count("tool_calls_planned") == 2
    assert event_types.count("tool_calls_finished") == 2
    assert event_types.count("run_succeeded") == 1
    write_result = events[-2].data["tool_results"][1]["result"]
    assert len(write_result) < 600


def test_distinct_run_tracking_hook_instances_do_not_share_run_id(p1_stores):
    run_store, trace_store = p1_stores
    first = RunTrackingHook(run_store=run_store, trace_store=trace_store)
    second = RunTrackingHook(run_store=run_store, trace_store=trace_store)

    asyncio.run(first.before_execute_tools(make_context(tool_calls=[tool_call("exec", {"cmd": "one"})])))
    asyncio.run(second.before_execute_tools(make_context(tool_calls=[tool_call("exec", {"cmd": "two"})])))

    assert first.run_id is not None
    assert second.run_id is not None
    assert first.run_id != second.run_id
    assert len(run_store.list()) == 2


def test_second_level_skill_creation_writes_to_workspace_root(tmp_path: Path):
    run_store = RunStore(tmp_path / "runs" / "runs.json")
    record = run_store.create("Review this reading report.")
    record = run_store.update(
        record.id,
        status="succeeded",
        output="Review structure and course connection.",
        error=None,
    )
    workspace_second_level = tmp_path / "workspace" / "skills" / "second_level"
    source_second_level = Path.cwd() / "skills" / "second_level"

    service = SecondLevelSkillService(root=workspace_second_level, run_store=run_store)
    metadata = service.create_from_run(
        run_id=record.id,
        name="Reading report reviewer",
        description="Review reading reports.",
    )

    skill_dir = workspace_second_level / metadata["id"]
    assert skill_dir.joinpath("SKILL.md").exists()
    assert skill_dir.joinpath("metadata.json").exists()
    assert source_second_level != workspace_second_level
    assert not source_second_level.joinpath(metadata["id"]).exists()


def test_skills_loader_finds_workspace_second_level_user_and_builtin(tmp_path: Path):
    workspace = tmp_path / "workspace"
    builtin = tmp_path / "builtin"
    write_skill(
        workspace / "skills" / "user" / "user-review",
        name="user-review",
        description="User workspace review skill.",
    )
    write_skill(
        workspace / "skills" / "second_level" / "reading-report-review",
        name="reading-report-review",
        description="Second-level reading report review skill.",
    )
    write_skill(
        builtin / "builtin-summary",
        name="builtin-summary",
        description="Builtin summary skill.",
    )

    loader = SkillsLoader(workspace, builtin_skills_dir=builtin)
    skills = {entry["name"]: entry for entry in loader.list_skills(filter_unavailable=False)}

    assert skills["user-review"]["source"] == "workspace:user"
    assert skills["reading-report-review"]["source"] == "workspace:second_level"
    assert skills["builtin-summary"]["source"] == "builtin"
    summary = loader.build_skills_summary()
    assert "reading-report-review" in summary
    assert "Second-level reading report review skill." in summary
    assert "user-review" in summary
    assert "User workspace review skill." in summary


def test_builtin_skill_lifecycle_is_always_loaded(tmp_path: Path):
    loader = SkillsLoader(tmp_path / "workspace")

    always_skills = loader.get_always_skills()

    assert "skill-lifecycle" in always_skills


def test_skill_creator_requires_init_script_for_workspace_user_skills():
    content = Path("skills/builtin/skill-creator/SKILL.md").read_text(encoding="utf-8")

    assert "Do not create a first-level skill until the user has confirmed creation" in content
    assert "scripts/init_skill.py" in content
    assert "--path <workspace>/skills/user" in content
    assert "Never write first-level user skills into `skills/builtin`" in content


def test_skill_creator_init_script_creates_workspace_user_skill(tmp_path: Path):
    workspace = tmp_path / "workspace"
    user_skills = workspace / "skills" / "user"
    script = Path("skills/builtin/skill-creator/scripts/init_skill.py")

    result = subprocess.run(
        [
            sys.executable,
            str(script),
            "Customer Call QA",
            "--path",
            str(user_skills),
            "--resources",
            "references",
        ],
        cwd=Path.cwd(),
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr or result.stdout
    skill_dir = user_skills / "customer-call-qa"
    skill_file = skill_dir / "SKILL.md"
    assert skill_file.exists()
    assert skill_dir.joinpath("references").is_dir()
    content = skill_file.read_text(encoding="utf-8")
    assert "name: customer-call-qa" in content
    assert "<workspace>" not in str(skill_file)
    assert "skills/user/customer-call-qa/SKILL.md" in str(skill_file)


def test_exec_tool_unix_env_preserves_parent_path(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("uniflo.agent.tools.shell._IS_WINDOWS", False)
    monkeypatch.setenv("PATH", "/opt/example/bin:/usr/bin")

    env = ExecTool()._build_env()

    assert env["PATH"] == "/opt/example/bin:/usr/bin"
    assert "HOME" in env
    assert "LANG" in env
    assert "TERM" in env


def test_exec_tool_path_append_supplements_parent_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr("uniflo.agent.tools.shell._IS_WINDOWS", False)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    tool_bin = tmp_path / "bin"
    tool_bin.mkdir()
    fake_tool = tool_bin / "fake-path-append-tool"
    fake_tool.write_text("#!/bin/sh\nprintf path-append-ok\n", encoding="utf-8")
    fake_tool.chmod(0o755)
    tool = ExecTool(working_dir=str(tmp_path), path_append=str(tool_bin))

    result = asyncio.run(tool.execute("fake-path-append-tool"))

    assert "path-append-ok" in result
    assert "Exit code: 0" in result


def test_exec_tool_timeout_is_idle_timeout(tmp_path: Path):
    tool = ExecTool(working_dir=str(tmp_path))

    result = asyncio.run(
        tool.execute(
            "for i in 1 2 3 4 5; do printf \"tick-$i\\n\"; sleep 0.35; done",
            timeout=1,
        )
    )

    assert "tick-1" in result
    assert "tick-5" in result
    assert "Exit code: 0" in result


def test_exec_tool_idle_timeout_without_output(tmp_path: Path):
    tool = ExecTool(working_dir=str(tmp_path))

    result = asyncio.run(tool.execute("sleep 1.2; printf late", timeout=1))

    assert result == "Error: Command timed out after 1 seconds without output"


def test_exec_tool_streams_live_progress(tmp_path: Path):
    tool = ExecTool(working_dir=str(tmp_path))
    progress: list[str] = []

    async def on_progress(content: str, **_: object) -> None:
        progress.append(content)

    result = asyncio.run(
        tool.execute(
            "printf 'hello-progress\\n'; printf 'warn-progress\\n' >&2",
            _progress_callback=on_progress,
        )
    )

    assert "hello-progress" in result
    assert "warn-progress" in result
    assert any("STDOUT" in item and "hello-progress" in item for item in progress)
    assert any("STDERR" in item and "warn-progress" in item for item in progress)


def test_workspace_skill_overrides_same_name_builtin(tmp_path: Path):
    workspace = tmp_path / "workspace"
    builtin = tmp_path / "builtin"
    write_skill(
        workspace / "skills" / "user" / "overlap",
        name="overlap",
        description="Workspace version.",
        body="workspace body",
    )
    write_skill(
        builtin / "overlap",
        name="overlap",
        description="Builtin version.",
        body="builtin body",
    )

    loader = SkillsLoader(workspace, builtin_skills_dir=builtin)
    entries = [entry for entry in loader.list_skills(filter_unavailable=False) if entry["name"] == "overlap"]

    assert len(entries) == 1
    assert entries[0]["source"] == "workspace:user"
    assert "workspace body" in (loader.load_skill("overlap") or "")
    assert "builtin body" not in (loader.load_skill("overlap") or "")


def test_api_p1_stores_are_scoped_to_agent_workspace(tmp_path: Path):
    workspace = tmp_path / "runtime-workspace"
    agent = SimpleNamespace(workspace=workspace)

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", NotAppKeyWarning)
        app = create_app(agent)

    assert app["run_service"].store.path == workspace / "runs" / "runs.json"
    assert app["trace_store"].path == workspace / "trace" / "events.jsonl"
    assert app["asset_store"].path == workspace / "assets" / "assets.json"
    assert app["second_level_skill_service"].root == workspace / "skills" / "second_level"


def test_post_api_runs_is_disabled_to_avoid_duplicate_auto_runs():
    request = make_mocked_request("POST", "/api/runs")

    response = asyncio.run(handle_create_run(request))

    assert response.status == 410
    assert b"Runs are created automatically" in response.body


def test_post_second_level_skill_run_is_disabled_to_avoid_explicit_skill_execution():
    request = make_mocked_request("POST", "/api/second-level-skills/sls_test/run")

    response = asyncio.run(handle_run_second_level_skill(request))

    assert response.status == 410
    assert b"agent discovers and uses workspace Skills automatically" in response.body
