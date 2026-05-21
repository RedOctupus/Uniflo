import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from uniflo.agent.access_policy import ToolAccessPolicy
from uniflo.agent.tools.file_manage import FileManageTool
from uniflo.agent.tools.filesystem import ReadFileTool, WriteFileTool
from uniflo.agent.tools.search import GrepTool
from uniflo.agent.tools.shell import ExecTool
from uniflo.api.server import handle_runtime_status


def _policy(workspace: Path, **kwargs) -> ToolAccessPolicy:
    cfg = SimpleNamespace(
        filesystem_mode=kwargs.get("filesystem_mode", "workspace"),
        write_scope=kwargs.get("write_scope", "workspace"),
        manage_scope=kwargs.get("manage_scope", "workspace"),
        exec_scope=kwargs.get("exec_scope", "workspace"),
    )
    return ToolAccessPolicy.build(
        workspace=workspace,
        config=cfg,
        browser_roots=kwargs.get("browser_roots"),
    )


def test_default_policy_blocks_external_write_and_read(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    (ext / "note.txt").write_text("outside", encoding="utf-8")
    policy = _policy(ws)

    read = ReadFileTool(workspace=ws, access_policy=policy)
    write = WriteFileTool(workspace=ws, access_policy=policy)

    assert "Access denied" in asyncio.run(read.execute(path=str(ext / "note.txt")))
    assert "Access denied" in asyncio.run(
        write.execute(path=str(ext / "new.txt"), content="no")
    )
    assert "Successfully wrote" in asyncio.run(
        write.execute(path="outputs/result.txt", content="ok")
    )


def test_scoped_root_allows_read_search_but_not_write(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    (ext / "note.txt").write_text("needle", encoding="utf-8")
    policy = _policy(ws).with_read_search_roots([ext])

    read = ReadFileTool(workspace=ext, access_policy=policy)
    grep = GrepTool(workspace=ext, access_policy=policy)
    write = WriteFileTool(workspace=ext, access_policy=policy)

    assert "needle" in asyncio.run(read.execute(path="note.txt"))
    assert "note.txt" in asyncio.run(grep.execute(pattern="needle", path="."))
    assert "Access denied" in asyncio.run(
        write.execute(path="created.txt", content="no")
    )


def test_deny_first_blocks_secret_files_even_inside_scoped_root(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    (ext / ".env").write_text("DEEPSEEK_API_KEY=secret", encoding="utf-8")
    (ext / "public.txt").write_text("DEEPSEEK_API_KEY docs", encoding="utf-8")
    policy = _policy(ws).with_read_search_roots([ext])

    read = ReadFileTool(workspace=ext, access_policy=policy)
    grep = GrepTool(workspace=ext, access_policy=policy)

    assert "deny.secret" in asyncio.run(read.execute(path=".env"))
    result = asyncio.run(grep.execute(pattern="DEEPSEEK_API_KEY", path="."))
    assert "public.txt" in result
    assert ".env" not in result


def test_full_filesystem_does_not_imply_external_exec(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    (ext / "note.txt").write_text("outside", encoding="utf-8")
    policy = _policy(
        ws,
        filesystem_mode="full",
        write_scope="full",
        manage_scope="full",
        exec_scope="workspace",
    )

    read = ReadFileTool(workspace=ws, access_policy=policy)
    exec_tool = ExecTool(working_dir=str(ws), restrict_to_workspace=True, access_policy=policy)

    assert "outside" in asyncio.run(read.execute(path=str(ext / "note.txt")))
    assert "Access denied" in asyncio.run(
        exec_tool.execute(command="echo ok", working_dir=str(ext))
    )


def test_browser_roots_scope_is_explicit_and_does_not_grant_exec(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    (ext / "note.txt").write_text("outside", encoding="utf-8")
    policy = _policy(ws, filesystem_mode="browser_roots", browser_roots=[ext])

    read = ReadFileTool(workspace=ws, access_policy=policy)
    exec_tool = ExecTool(working_dir=str(ws), restrict_to_workspace=True, access_policy=policy)

    assert "outside" in asyncio.run(read.execute(path=str(ext / "note.txt")))
    assert "Access denied" in asyncio.run(
        exec_tool.execute(command="echo ok", working_dir=str(ext))
    )


def test_library_directory_requires_library_tools(tmp_path: Path):
    ws = tmp_path / "workspace"
    library = tmp_path / "library"
    ws.mkdir()
    library.mkdir()
    (library / "index.json").write_text("{}", encoding="utf-8")
    policy = ToolAccessPolicy.build(workspace=ws, library_root=library)
    read = ReadFileTool(workspace=ws, access_policy=policy)

    result = asyncio.run(read.execute(path=str(library / "index.json")))

    assert "library files must be accessed through library tools" in result
    assert "deny.library.direct_tool_access" in result


def test_file_manage_denies_external_move_but_allows_workspace_move(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    (ws / "a.txt").write_text("a", encoding="utf-8")
    (ext / "b.txt").write_text("b", encoding="utf-8")
    policy = _policy(ws)
    tool = FileManageTool(workspace=ws, access_policy=policy)

    denied = asyncio.run(tool.execute(action="move", path=str(ext / "b.txt"), dest="b.txt"))
    assert "Access denied" in denied

    ok = asyncio.run(tool.execute(action="move", path="a.txt", dest="moved.txt"))
    assert "OK move" in ok
    assert (ws / "moved.txt").is_file()


def test_exec_cannot_be_used_for_ordinary_file_operations_when_disabled(tmp_path: Path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    policy = _policy(ws)
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=policy,
    )

    for command in ("mv a.txt b.txt", "cp a.txt b.txt", "rm a.txt"):
        result = asyncio.run(tool.execute(command=command))
        assert "Shell file operations are disabled" in result
        assert "file_manage" in result


def test_policy_describe_reports_workspace_first_defaults(tmp_path: Path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    summary = _policy(ws).describe()

    assert summary["filesystem_mode"] == "workspace"
    assert summary["exec_scope"] == "workspace"
    assert summary["deny"]["secrets"] is True
    assert str(ws.resolve()) in summary["write_roots"]


@pytest.mark.asyncio
async def test_runtime_status_reports_tool_access_policy(tmp_path: Path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    policy = _policy(ws)

    class _Loop:
        workspace = ws
        _mcp_servers: dict = {}
        _mcp_connected = False
        restrict_to_workspace = False
        access_policy = policy

    app = web.Application()
    app["agent_loop"] = _Loop()
    app["model_name"] = "m"
    app["workspace_root"] = ws
    app["runtime_config"] = None
    req = make_mocked_request("GET", "/api/runtime/status", app=app)

    resp = await handle_runtime_status(req)
    body = json.loads(resp.text)

    assert resp.status == 200
    assert body["tool_access"]["filesystem_mode"] == "workspace"
    assert body["tool_access"]["exec_scope"] == "workspace"
    assert body["tool_access"]["deny"]["secrets"] is True
