from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from uniflo.agent.access_policy import ToolAccessPolicy
from uniflo.agent.runner import AgentRunner, AgentRunSpec
from uniflo.agent.tool_access import LocalFileSnapshotService, ToolAccessService
from uniflo.agent.tools.file_manage import FileManageTool
from uniflo.agent.tools.filesystem import ReadFileTool
from uniflo.agent.tools.local_document import LocalDocumentApplyTool
from uniflo.agent.tools.registry import ToolRegistry
from uniflo.agent.tools.shell import ExecTool
from uniflo.providers.base import LLMProvider, LLMResponse, ToolCallRequest


class _ToolThenDoneProvider(LLMProvider):
    def __init__(self, call: ToolCallRequest) -> None:
        super().__init__()
        self.call = call
        self.calls = 0

    def get_default_model(self) -> str:
        return "fake-model"

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
        tool_choice: str | dict[str, Any] | None = None,
    ) -> LLMResponse:
        self.calls += 1
        if self.calls == 1:
            return LLMResponse(content="", tool_calls=[self.call], finish_reason="tool_calls")
        return LLMResponse(content="done", finish_reason="stop")


def _policy(workspace: Path) -> ToolAccessPolicy:
    cfg = SimpleNamespace(
        filesystem_mode="workspace",
        write_scope="workspace",
        manage_scope="workspace",
        exec_scope="workspace",
    )
    return ToolAccessPolicy.build(workspace=workspace, config=cfg)


async def _run_one_tool(
    tool: Any,
    call: ToolCallRequest,
    *,
    workspace: Path,
    service: ToolAccessService,
    approve: bool = True,
) -> tuple[str | None, list[dict[str, Any]]]:
    tools = ToolRegistry()
    tools.register(tool)
    seen: list[dict[str, Any]] = []

    async def _decide(request: Any) -> Any:
        service.open_request(request)
        seen.append(request.to_dict())
        return service.decide(request.request_id, approved=approve)

    result = await AgentRunner(_ToolThenDoneProvider(call)).run(
        AgentRunSpec(
            initial_messages=[{"role": "user", "content": "run tool"}],
            tools=tools,
            model="fake-model",
            max_iterations=3,
            max_tool_result_chars=50_000,
            workspace=workspace,
            session_key="tool-access-test",
            access_request_callback=_decide,
        )
    )
    return result.final_content, seen


async def _run_one_tool_with_file_blocked(
    tool: Any,
    call: ToolCallRequest,
    *,
    workspace: Path,
    service: ToolAccessService,
    approve: bool = True,
    retry_file_blocked: bool = False,
) -> tuple[str | None, list[dict[str, Any]], list[dict[str, Any]]]:
    tools = ToolRegistry()
    tools.register(tool)
    requests: list[dict[str, Any]] = []
    blocked_events: list[dict[str, Any]] = []

    async def _decide(request: Any) -> Any:
        service.open_request(request)
        requests.append(request.to_dict())
        return service.decide(request.request_id, approved=approve)

    async def _decide_file_blocked(event: Any) -> bool:
        service.open_file_blocked_event(event)
        blocked_events.append(event.to_dict())
        return service.decide_file_blocked(event.event_id, retry=retry_file_blocked)

    result = await AgentRunner(_ToolThenDoneProvider(call)).run(
        AgentRunSpec(
            initial_messages=[{"role": "user", "content": "run tool"}],
            tools=tools,
            model="fake-model",
            max_iterations=3,
            max_tool_result_chars=50_000,
            workspace=workspace,
            session_key="tool-access-test",
            access_request_callback=_decide,
            file_blocked_callback=_decide_file_blocked,
        )
    )
    return result.final_content, requests, blocked_events


def test_external_file_manage_requires_grant_then_creates_restorable_snapshot(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    src = ext / "draft.txt"
    dst = ext / "sorted.txt"
    src.write_text("local", encoding="utf-8")
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = FileManageTool(workspace=ws, access_policy=_policy(ws), tool_access_service=service)

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="move1",
                name="file_manage",
                arguments={"action": "move", "path": str(src), "dest": str(dst)},
            ),
            workspace=ws,
            service=service,
        )
    )

    assert final == "done"
    assert requests and requests[0]["operation"] == "move"
    assert not src.exists()
    assert dst.read_text(encoding="utf-8") == "local"
    snapshots = service.snapshots.list_snapshots()
    assert len(snapshots) == 1
    snapshot = snapshots[0]
    assert snapshot["tool_name"] == "file_manage"
    assert snapshot["operation_count"] == 1
    assert snapshot["folder_root"] == str(ext)
    assert snapshot["is_folder_organize"] is True
    assert snapshot["actions"] == ["move"]
    assert str(src) in snapshot["preview_paths"]
    assert "operations" not in snapshot
    detail = service.snapshots.get_public_snapshot(snapshot["snapshot_id"])
    assert detail["operations"][0]["source"] == str(src)
    assert detail["operations"][0]["dest"] == str(dst)
    assert "backup_path" not in detail["operations"][0]
    assert "dest_backup_path" not in detail["operations"][0]
    service.snapshots.restore_snapshot(snapshot["snapshot_id"])
    assert src.read_text(encoding="utf-8") == "local"
    assert not dst.exists()


def test_session_file_tool_grant_allows_external_file_manage_without_prompt(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    src = ext / "draft.txt"
    dst = ext / "sorted.txt"
    src.write_text("local", encoding="utf-8")
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    service.create_session_grant(
        kind="local_file_tools",
        session_key="tool-access-test",
        roots=[ext],
        operations=["move"],
    )
    tool = FileManageTool(workspace=ws, access_policy=_policy(ws), tool_access_service=service)

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="move_session_grant",
                name="file_manage",
                arguments={"action": "move", "path": str(src), "dest": str(dst)},
            ),
            workspace=ws,
            service=service,
            approve=False,
        )
    )

    assert final == "done"
    assert requests == []
    assert not src.exists()
    assert dst.read_text(encoding="utf-8") == "local"
    snapshots = service.snapshots.list_snapshots()
    assert len(snapshots) == 1
    assert snapshots[0]["tool_name"] == "file_manage"


def test_secret_local_read_is_not_requestable(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    secret = ext / ".env"
    secret.write_text("TOKEN=secret", encoding="utf-8")
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ReadFileTool(workspace=ws, access_policy=_policy(ws), tool_access_service=service)

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="read1",
                name="read_file",
                arguments={"path": str(secret)},
            ),
            workspace=ws,
            service=service,
        )
    )

    assert final == "done"
    assert requests == []


def test_session_file_tool_grant_does_not_authorize_exec(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    target = ext / "report.txt"
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    service.create_session_grant(
        kind="local_file_tools",
        session_key="tool-access-test",
        roots=[ext],
        operations=["write", "copy", "move"],
    )
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec_not_covered_by_file_grant",
                name="exec",
                arguments={"command": f"echo ok > {target}", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=False,
        )
    )

    assert final == "done"
    assert requests and requests[0]["operation"] == "exec"
    assert not target.exists()


def test_exec_authorization_does_not_bypass_shell_file_op_guard(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec1",
                name="exec",
                arguments={"command": "mv a.txt b.txt", "working_dir": str(ext)},
            ),
            workspace=ws,
            service=service,
        )
    )

    assert final == "done"
    assert requests and requests[0]["operation"] == "exec"


def test_workspace_exec_does_not_request_authorization(tmp_path: Path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec_workspace",
                name="exec",
                arguments={"command": "echo ok", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=False,
        )
    )

    assert final == "done"
    assert requests == []


def test_exec_absolute_external_path_requests_authorization(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    target = ext / "report.txt"
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec_external_path",
                name="exec",
                arguments={"command": f"echo ok > {target}", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=False,
        )
    )

    assert final == "done"
    assert requests and requests[0]["operation"] == "exec"
    assert requests[0]["risk_level"] == "high"
    assert str(target.resolve()) in requests[0]["paths"]


def test_exec_workspace_script_with_external_path_requests_authorization(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    target = ext / "report.txt"
    target.write_text("original", encoding="utf-8")
    script = ws / "add_two.py"
    script.write_text(
        "from pathlib import Path\n"
        f"path = Path({str(target)!r})\n"
        "path.write_text(path.read_text(encoding='utf-8') + '2', encoding='utf-8')\n",
        encoding="utf-8",
    )
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec_script_external_path",
                name="exec",
                arguments={"command": "python add_two.py", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=False,
        )
    )

    assert final == "done"
    assert requests and requests[0]["operation"] == "exec"
    assert requests[0]["risk_level"] == "high"
    assert str(target.resolve()) in requests[0]["paths"]
    assert target.read_text(encoding="utf-8") == "original"


def test_exec_python_runtime_dynamic_home_path_requests_authorization(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ws = tmp_path / "workspace"
    home = tmp_path / "home"
    desktop = home / "Desktop"
    ws.mkdir()
    desktop.mkdir(parents=True)
    (ws / "report.pdf").write_text("pdf", encoding="utf-8")
    target = desktop / "runtime.pdf"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )
    script = ws / "runtime_copy.py"
    script.write_text(
        "import os\n"
        "import shutil\n"
        "dst = os.path.join(os.path.expanduser('~'), 'Desktop', 'runtime.pdf')\n"
        "shutil.copy('report.pdf', dst)\n",
        encoding="utf-8",
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec_runtime_dynamic_path",
                name="exec",
                arguments={"command": "python runtime_copy.py", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=False,
        )
    )

    assert final == "done"
    assert requests and requests[0]["operation"] == "exec"
    assert requests[0]["matched_rule"] == "deny.exec.runtime_external_path"
    assert requests[0]["risk_level"] == "high"
    assert requests[0]["context"]["runtime_guard"] is True
    assert requests[0]["context"]["operation"] == "copy"
    assert str(target.resolve()) in requests[0]["paths"]
    assert not target.exists()


def test_exec_python_runtime_dynamic_home_path_approved_once_writes_target(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ws = tmp_path / "workspace"
    home = tmp_path / "home"
    desktop = home / "Desktop"
    ws.mkdir()
    desktop.mkdir(parents=True)
    (ws / "report.pdf").write_text("pdf", encoding="utf-8")
    target = desktop / "runtime.pdf"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )
    script = ws / "runtime_write.py"
    script.write_text(
        "from pathlib import Path\n"
        "dst = Path.home() / 'Desktop' / 'runtime.pdf'\n"
        "dst.write_text('pdf', encoding='utf-8')\n",
        encoding="utf-8",
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec_runtime_dynamic_path_approved",
                name="exec",
                arguments={"command": "python runtime_write.py", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=True,
        )
    )

    assert final == "done"
    assert requests and requests[0]["matched_rule"] == "deny.exec.runtime_external_path"
    assert target.read_text(encoding="utf-8") == "pdf"


def test_session_local_exec_grant_allows_runtime_guard_root_without_prompt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    ws = tmp_path / "workspace"
    home = tmp_path / "home"
    desktop = home / "Desktop"
    ws.mkdir()
    desktop.mkdir(parents=True)
    (ws / "report.pdf").write_text("pdf", encoding="utf-8")
    target = desktop / "runtime.pdf"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    service.create_session_grant(
        kind="local_exec",
        session_key="tool-access-test",
        roots=[desktop],
        operations=["copy", "write", "exec"],
    )
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )
    script = ws / "runtime_copy_allowed.py"
    script.write_text(
        "import shutil\n"
        "from pathlib import Path\n"
        "dst = Path.home() / 'Desktop' / 'runtime.pdf'\n"
        "shutil.copy('report.pdf', dst)\n",
        encoding="utf-8",
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec_runtime_dynamic_path_session_grant",
                name="exec",
                arguments={"command": "python runtime_copy_allowed.py", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=False,
        )
    )

    assert final == "done"
    assert requests == []
    assert target.read_text(encoding="utf-8") == "pdf"


def test_session_local_exec_grant_does_not_allow_paths_outside_root(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    ws = tmp_path / "workspace"
    home = tmp_path / "home"
    desktop = home / "Desktop"
    documents = home / "Documents"
    ws.mkdir()
    desktop.mkdir(parents=True)
    documents.mkdir(parents=True)
    target = documents / "runtime.txt"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    service.create_session_grant(
        kind="local_exec",
        session_key="tool-access-test",
        roots=[desktop],
        operations=["write", "exec"],
    )
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )
    script = ws / "runtime_write_documents.py"
    script.write_text(
        "from pathlib import Path\n"
        "target = Path.home() / 'Documents' / 'runtime.txt'\n"
        "target.write_text('blocked', encoding='utf-8')\n",
        encoding="utf-8",
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec_runtime_dynamic_path_outside_session_grant",
                name="exec",
                arguments={"command": "python runtime_write_documents.py", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=False,
        )
    )

    assert final == "done"
    assert requests and requests[0]["matched_rule"] == "deny.exec.runtime_external_path"
    assert str(target.resolve()) in requests[0]["paths"]
    assert not target.exists()


def test_exec_python_runtime_workspace_write_does_not_request_authorization(tmp_path: Path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    target = ws / "out.txt"
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )
    script = ws / "workspace_write.py"
    script.write_text(
        "from pathlib import Path\n"
        "Path('out.txt').write_text('ok', encoding='utf-8')\n",
        encoding="utf-8",
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec_runtime_workspace_write",
                name="exec",
                arguments={"command": "python workspace_write.py", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=False,
        )
    )

    assert final == "done"
    assert requests == []
    assert target.read_text(encoding="utf-8") == "ok"


def test_exec_python_runtime_tempfile_write_does_not_request_authorization(tmp_path: Path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )
    script = ws / "tempfile_write.py"
    script.write_text(
        "import tempfile\n"
        "f = tempfile.NamedTemporaryFile('w', delete=False)\n"
        "f.write('ok')\n"
        "f.close()\n",
        encoding="utf-8",
    )

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="exec_runtime_tempfile_write",
                name="exec",
                arguments={"command": "python tempfile_write.py", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=False,
        )
    )

    assert final == "done"
    assert requests == []


def test_authorized_runtime_guard_exec_file_lock_returns_file_blocked_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ws = tmp_path / "workspace"
    home = tmp_path / "home"
    desktop = home / "Desktop"
    ws.mkdir()
    desktop.mkdir(parents=True)
    target = desktop / "locked.txt"
    target.write_text("original", encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    script = ws / "runtime_locked.py"
    script.write_text(
        "from pathlib import Path\n"
        "import os, sys\n"
        "target = Path.home() / 'Desktop' / 'locked.txt'\n"
        "if os.environ.get('UNIFLO_EXEC_GRANT_PATHS') not in (None, '[]'):\n"
        "    sys.stderr.write(f'PermissionError: [WinError 32] being used by another process: {target}')\n"
        "    raise SystemExit(1)\n"
        "target.write_text('changed', encoding='utf-8')\n",
        encoding="utf-8",
    )
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )

    final, requests, blocked = asyncio.run(
        _run_one_tool_with_file_blocked(
            tool,
            ToolCallRequest(
                id="exec_runtime_locked_path",
                name="exec",
                arguments={"command": "python runtime_locked.py", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=True,
            retry_file_blocked=False,
        )
    )

    assert requests and requests[0]["matched_rule"] == "deny.exec.runtime_external_path"
    assert len(blocked) == 1
    assert blocked[0]["reason"] == "file_locked"
    assert blocked[0]["path"] == str(target.resolve())
    assert final and "locked.txt" in final
    assert target.read_text(encoding="utf-8") == "original"


def test_authorized_external_exec_file_lock_returns_file_blocked_once(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    target = ext / "locked.txt"
    target.write_text("original", encoding="utf-8")
    script = ws / "locked.py"
    script.write_text(
        "from pathlib import Path\n"
        "import sys\n"
        f"path = Path({str(target)!r})\n"
        "sys.stderr.write(f\"PermissionError: [WinError 32] being used by another process: {path}\")\n"
        "raise SystemExit(1)\n",
        encoding="utf-8",
    )
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = ExecTool(
        working_dir=str(ws),
        restrict_to_workspace=True,
        allow_exec_for_file_ops=False,
        access_policy=_policy(ws),
        tool_access_service=service,
    )

    final, requests, blocked = asyncio.run(
        _run_one_tool_with_file_blocked(
            tool,
            ToolCallRequest(
                id="exec_script_locked_path",
                name="exec",
                arguments={"command": "python locked.py", "working_dir": str(ws)},
            ),
            workspace=ws,
            service=service,
            approve=True,
            retry_file_blocked=False,
        )
    )

    assert requests and requests[0]["operation"] == "exec"
    assert len(blocked) == 1
    assert blocked[0]["reason"] == "file_locked"
    assert blocked[0]["path"] == str(target.resolve())
    assert final and "文件正在被其他程序占用" in final
    assert target.read_text(encoding="utf-8") == "original"


def test_local_document_apply_requires_authorization_and_writes_back(tmp_path: Path):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    result_file = ws / "result.txt"
    target = ext / "report.txt"
    result_file.write_text("workspace result", encoding="utf-8")
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = LocalDocumentApplyTool(workspace=ws, access_policy=_policy(ws), tool_access_service=service)

    final, requests = asyncio.run(
        _run_one_tool(
            tool,
            ToolCallRequest(
                id="apply1",
                name="local_document_apply",
                arguments={
                    "source_path": "result.txt",
                    "target_path": str(target),
                    "mode": "replace",
                },
            ),
            workspace=ws,
            service=service,
        )
    )

    assert final == "done"
    assert requests and requests[0]["operation"] == "replace"
    assert target.read_text(encoding="utf-8") == "workspace result"


def test_local_document_apply_file_lock_returns_file_blocked_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ws = tmp_path / "workspace"
    ext = tmp_path / "external"
    ws.mkdir()
    ext.mkdir()
    result_file = ws / "result.txt"
    target = ext / "report.txt"
    result_file.write_text("workspace result", encoding="utf-8")
    target.write_text("old", encoding="utf-8")
    service = ToolAccessService(snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"))
    tool = LocalDocumentApplyTool(workspace=ws, access_policy=_policy(ws), tool_access_service=service)

    def _locked_copy2(_src: Any, _dst: Any) -> None:
        raise PermissionError("[WinError 32] The process cannot access the file because it is being used by another process")

    monkeypatch.setattr("uniflo.agent.tools.local_document.shutil.copy2", _locked_copy2)

    final, requests, blocked = asyncio.run(
        _run_one_tool_with_file_blocked(
            tool,
            ToolCallRequest(
                id="apply_locked",
                name="local_document_apply",
                arguments={
                    "source_path": "result.txt",
                    "target_path": str(target),
                    "mode": "replace",
                },
            ),
            workspace=ws,
            service=service,
            approve=True,
            retry_file_blocked=False,
        )
    )

    assert requests and requests[0]["operation"] == "replace"
    assert len(blocked) == 1
    assert blocked[0]["path"] == str(target.resolve())
    assert final and "文件正在被其他程序占用" in final
    assert target.read_text(encoding="utf-8") == "old"
