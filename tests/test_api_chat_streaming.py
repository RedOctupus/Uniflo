"""API 流式 SSE：校验 progress / thinking / content 字段出现在响应体中。"""

from __future__ import annotations

import asyncio
import json

from aiohttp import FormData, web, ClientSession

import uniflo.api.server as server_mod
from uniflo.api.server import create_app
from uniflo.agent.loop import AgentLoop
from uniflo.agent.tool_access import LocalFileSnapshotService, ToolAccessService
from uniflo.agent.tools.registry import ToolRegistry
from uniflo.bus.queue import MessageBus
from uniflo.bus.events import OutboundMessage
from uniflo.providers.base import LLMProvider, LLMResponse, ToolCallRequest
from uniflo.session.manager import SessionManager


class _FakeAgentLoop:
    def __init__(self, root) -> None:
        self.workspace = root
        self.sessions = SessionManager(root)

    async def process_direct(self, **kwargs):
        on_stream = kwargs.get("on_stream")
        on_progress = kwargs.get("on_progress")
        on_reasoning_stream = kwargs.get("on_reasoning_stream")
        on_stream_end = kwargs.get("on_stream_end")
        if on_progress:
            await on_progress("qa_tool_step")
        if on_reasoning_stream:
            await on_reasoning_stream("qa_think_token")
        if on_stream:
            await on_stream("A")
            await on_stream("B")
        if on_stream_end:
            await on_stream_end(resuming=False)
        return OutboundMessage(
            channel="api",
            chat_id="direct",
            content="AB",
            metadata={},
        )


class _SlowFakeAgentLoop:
    def __init__(self, root) -> None:
        self.workspace = root
        self.sessions = SessionManager(root)
        self.done = asyncio.Event()
        self.sse_disconnected = asyncio.Event()

    async def process_direct(self, **kwargs):
        session_key = kwargs["session_key"]
        session = self.sessions.get_or_create(session_key)
        session.add_message("user", kwargs.get("content") or "")
        session.metadata["pending_user_turn"] = True
        self.sessions.save(session)
        on_stream = kwargs.get("on_stream")
        on_stream_end = kwargs.get("on_stream_end")
        if on_stream:
            await on_stream("draft")
        await asyncio.sleep(0.2)
        session = self.sessions.get_or_create(session_key)
        session.add_message("assistant", "draft final")
        session.metadata.pop("pending_user_turn", None)
        session.metadata.pop("runtime_checkpoint", None)
        self.sessions.save(session)
        if on_stream:
            await on_stream(" final")
        if on_stream_end:
            await on_stream_end(resuming=False)
        self.done.set()
        return OutboundMessage(channel="api", chat_id="direct", content="draft final", metadata={})


class _ProgressOnlyFinalFakeAgentLoop:
    def __init__(self, root) -> None:
        self.workspace = root
        self.sessions = SessionManager(root)

    async def process_direct(self, **kwargs):
        session_key = kwargs["session_key"]
        session = self.sessions.get_or_create(session_key)
        session.add_message("user", kwargs.get("content") or "")
        self.sessions.save(session)
        on_progress = kwargs.get("on_progress")
        on_stream_end = kwargs.get("on_stream_end")
        if on_progress:
            await on_progress("qa_progress_before_final")
        session = self.sessions.get_or_create(session_key)
        session.add_message("assistant", "need visible final")
        self.sessions.save(session)
        if on_stream_end:
            await on_stream_end(resuming=False)
        return OutboundMessage(channel="api", chat_id="direct", content="need visible final", metadata={})


class _FileBlockedFakeAgentLoop:
    def __init__(self, root) -> None:
        self.workspace = root
        self.sessions = SessionManager(root)

    async def process_direct(self, **kwargs):
        on_file_blocked = kwargs.get("on_file_blocked")
        on_stream_end = kwargs.get("on_stream_end")
        if on_file_blocked:
            await on_file_blocked(
                {
                    "event_id": "file_blocked_test",
                    "tool_name": "exec",
                    "operation": "exec",
                    "path": r"C:\Users\me\Downloads\a.docx",
                    "reason": "file_locked",
                    "message": "文件正在被其他程序占用",
                    "retryable": True,
                }
            )
        if on_stream_end:
            await on_stream_end(resuming=False)
        return OutboundMessage(channel="api", chat_id="direct", content="blocked", metadata={})


class _NoisyAfterDisconnectFakeAgentLoop:
    def __init__(self, root) -> None:
        self.workspace = root
        self.sessions = SessionManager(root)
        self.done = asyncio.Event()
        self.sse_disconnected = asyncio.Event()

    async def process_direct(self, **kwargs):
        session_key = kwargs["session_key"]
        session = self.sessions.get_or_create(session_key)
        session.add_message("user", kwargs.get("content") or "")
        session.metadata["pending_user_turn"] = True
        self.sessions.save(session)
        on_stream = kwargs.get("on_stream")
        on_progress = kwargs.get("on_progress")
        on_stream_end = kwargs.get("on_stream_end")
        if on_stream:
            await on_stream("draft")
        await asyncio.sleep(0.2)
        if on_stream:
            await on_stream("probe")
        await asyncio.wait_for(self.sse_disconnected.wait(), timeout=3)
        for index in range(100):
            if on_progress:
                await on_progress(f"progress {index}")
            if on_stream:
                await on_stream("x")
        session = self.sessions.get_or_create(session_key)
        session.add_message("assistant", "draft" + ("x" * 100))
        session.metadata.pop("pending_user_turn", None)
        session.metadata.pop("runtime_checkpoint", None)
        self.sessions.save(session)
        if on_stream_end:
            await on_stream_end(resuming=False)
        self.done.set()
        return OutboundMessage(channel="api", chat_id="direct", content="done", metadata={})


class _CaptureAgentLoop:
    def __init__(self, root) -> None:
        self.workspace = root
        self.sessions = SessionManager(root)
        self.tools = ToolRegistry()
        self.last_kwargs = None

    async def process_direct(self, **kwargs):
        self.last_kwargs = kwargs
        return OutboundMessage(channel="api", chat_id="direct", content="ok", metadata={})


class _ReadFileProvider(LLMProvider):
    def __init__(self, path: str) -> None:
        super().__init__()
        self.path = path
        self.calls: list[list[dict]] = []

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
        self.calls.append(messages)
        if len(self.calls) == 1:
            return LLMResponse(
                content="",
                tool_calls=[
                    ToolCallRequest(
                        id="call_read",
                        name="read_file",
                        arguments={"path": self.path},
                    )
                ],
                finish_reason="tool_calls",
            )
        tool_content = str(messages[-1].get("content", ""))
        return LLMResponse(content=tool_content, finish_reason="stop")

    def get_default_model(self) -> str:
        return "fake"


def test_chat_completions_stream_includes_progress_thinking_content(tmp_path) -> None:
    asyncio.run(_test_chat_completions_stream_includes_progress_thinking_content(tmp_path))


async def _test_chat_completions_stream_includes_progress_thinking_content(tmp_path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    app = create_app(
        _FakeAgentLoop(root),
        model_name="uniflo",
        request_timeout=60.0,
    )
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        async with ClientSession() as session:
            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "stream": True,
                    "messages": [{"role": "user", "content": "hi"}],
                    "session_id": "test-stream-sse",
                },
            ) as resp:
                assert resp.status == 200
                assert "text/event-stream" in (resp.headers.get("Content-Type") or "")
                body = await resp.read()
    finally:
        await runner.cleanup()

    text = body.decode("utf-8", errors="replace")
    assert "请求已接入" in text or "uniflo_progress" in text
    assert "qa_tool_step" in text
    assert "qa_think_token" in text
    assert "A" in text and "B" in text
    assert "[DONE]" in text


def test_chat_completions_stream_emits_file_blocked_event(tmp_path) -> None:
    asyncio.run(_test_chat_completions_stream_emits_file_blocked_event(tmp_path))


async def _test_chat_completions_stream_emits_file_blocked_event(tmp_path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    app = create_app(
        _FileBlockedFakeAgentLoop(root),
        model_name="uniflo",
        request_timeout=60.0,
    )
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        async with ClientSession() as session:
            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "stream": True,
                    "messages": [{"role": "user", "content": "hi"}],
                    "session_id": "test-file-blocked-sse",
                },
            ) as resp:
                assert resp.status == 200
                body = await resp.read()
    finally:
        await runner.cleanup()

    text = body.decode("utf-8", errors="replace")
    assert "uniflo_file_blocked" in text
    assert "file_blocked_test" in text
    assert "file_locked" in text


def test_tool_access_snapshot_detail_endpoint_hides_backup_paths(tmp_path) -> None:
    asyncio.run(_test_tool_access_snapshot_detail_endpoint_hides_backup_paths(tmp_path))


async def _test_tool_access_snapshot_detail_endpoint_hides_backup_paths(tmp_path) -> None:
    root = tmp_path / "ws"
    external = tmp_path / "external"
    root.mkdir()
    external.mkdir()
    src = external / "draft.txt"
    dst = external / "sorted.txt"
    src.write_text("local", encoding="utf-8")
    loop = _FakeAgentLoop(root)
    loop.tool_access = ToolAccessService(
        snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"),
    )
    snapshot = loop.tool_access.snapshots.create_snapshot(
        tool_name="file_manage",
        operation="move",
        operations=[{"action": "move", "source": str(src), "dest": str(dst)}],
    )
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/api/tool-access/snapshots/{snapshot['snapshot_id']}"
        async with ClientSession() as session:
            async with session.get(url) as resp:
                assert resp.status == 200
                body = await resp.json()
    finally:
        await runner.cleanup()

    public_snapshot = body["snapshot"]
    assert public_snapshot["operation_count"] == 1
    assert public_snapshot["folder_root"] == str(external)
    assert public_snapshot["is_folder_organize"] is True
    assert public_snapshot["operations"][0]["source"] == str(src)
    assert public_snapshot["operations"][0]["dest"] == str(dst)
    assert "backup_path" not in public_snapshot["operations"][0]
    assert "dest_backup_path" not in public_snapshot["operations"][0]


def test_tool_access_session_grant_api_lifecycle(tmp_path) -> None:
    asyncio.run(_test_tool_access_session_grant_api_lifecycle(tmp_path))


async def _test_tool_access_session_grant_api_lifecycle(tmp_path) -> None:
    root = tmp_path / "ws"
    external = tmp_path / "external"
    root.mkdir()
    external.mkdir()
    loop = _FakeAgentLoop(root)
    loop.tool_access = ToolAccessService(
        snapshot_service=LocalFileSnapshotService(tmp_path / "tool_access"),
    )
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        base = f"http://127.0.0.1:{port}/api/tool-access/grants"
        async with ClientSession() as session:
            async with session.post(
                base,
                json={
                    "kind": "local_file_tools",
                    "session_key": "session-a",
                    "roots": [str(external)],
                    "operations": ["move"],
                },
            ) as resp:
                assert resp.status == 200
                created = await resp.json()
            grant_id = created["grant"]["grant_id"]

            async with session.get(f"{base}?session_key=session-a") as resp:
                assert resp.status == 200
                listed = await resp.json()
            assert [item["grant_id"] for item in listed["grants"]] == [grant_id]

            async with session.delete(f"{base}/{grant_id}") as resp:
                assert resp.status == 200

            async with session.get(f"{base}?session_key=session-a") as resp:
                assert resp.status == 200
                after_delete = await resp.json()
    finally:
        await runner.cleanup()

    assert after_delete["grants"] == []


def test_chat_completions_applies_storage_root_to_read_tools(tmp_path, monkeypatch) -> None:
    asyncio.run(_test_chat_completions_applies_storage_root_to_read_tools(tmp_path, monkeypatch))


async def _test_chat_completions_applies_storage_root_to_read_tools(tmp_path, monkeypatch) -> None:
    root = tmp_path / "ws"
    extra = tmp_path / "documents"
    root.mkdir()
    extra.mkdir()
    (extra / "notes.txt").write_text("storage root note", encoding="utf-8")
    monkeypatch.setenv(
        "UNIFLO_WEB_EXTRA_ROOTS",
        json.dumps([{"id": "docs", "label": "Docs", "path": str(extra)}]),
    )
    monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    loop = _CaptureAgentLoop(root)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        async with ClientSession() as session:
            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "messages": [{"role": "user", "content": "list files"}],
                    "workspace_root_id": "docs",
                    "session_id": "storage-root",
                },
            ) as resp:
                assert resp.status == 200
                await resp.read()
    finally:
        await runner.cleanup()
        monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    assert loop.last_kwargs is not None
    assert "exec" in loop.last_kwargs["disabled_tool_names"]
    assert str(extra) in loop.last_kwargs["runtime_context_lines"][0]
    assert "read_file, list_dir, glob, and grep tools are rooted there" in (
        loop.last_kwargs["runtime_context_lines"][0]
    )
    tools = loop.last_kwargs["tools"]
    listed = await tools.execute("list_dir", {"path": "."})
    assert "notes.txt" in listed
    blocked = await tools.execute("list_dir", {"path": str(root)})
    assert "outside allowed directory" in blocked


def test_chat_completions_uses_storage_root_tools_in_agent_runner(tmp_path, monkeypatch) -> None:
    asyncio.run(_test_chat_completions_uses_storage_root_tools_in_agent_runner(tmp_path, monkeypatch))


def test_chat_completions_applies_storage_subpath_to_read_tools(tmp_path, monkeypatch) -> None:
    asyncio.run(_test_chat_completions_applies_storage_subpath_to_read_tools(tmp_path, monkeypatch))


async def _test_chat_completions_applies_storage_subpath_to_read_tools(tmp_path, monkeypatch) -> None:
    root = tmp_path / "ws"
    extra = tmp_path / "documents"
    project = extra / "ProjectA"
    root.mkdir()
    project.mkdir(parents=True)
    (project / "notes.txt").write_text("project note", encoding="utf-8")
    (extra / "outside.txt").write_text("outside", encoding="utf-8")
    monkeypatch.setenv(
        "UNIFLO_WEB_EXTRA_ROOTS",
        json.dumps([{"id": "docs", "label": "Docs", "path": str(extra)}]),
    )
    monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    loop = _CaptureAgentLoop(root)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        async with ClientSession() as session:
            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "messages": [{"role": "user", "content": "list files"}],
                    "workspace_root_id": "docs",
                    "workspace_subpath": "ProjectA",
                    "session_id": "storage-subpath",
                },
            ) as resp:
                assert resp.status == 200
                await resp.read()
    finally:
        await runner.cleanup()
        monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    assert loop.last_kwargs is not None
    assert str(project) in loop.last_kwargs["runtime_context_lines"][0]
    tools = loop.last_kwargs["tools"]
    listed = await tools.execute("list_dir", {"path": "."})
    assert "notes.txt" in listed
    assert "outside.txt" not in listed
    blocked = await tools.execute("list_dir", {"path": ".."})
    assert "outside allowed directory" in blocked


def test_chat_completions_multipart_applies_storage_subpath(tmp_path, monkeypatch) -> None:
    asyncio.run(_test_chat_completions_multipart_applies_storage_subpath(tmp_path, monkeypatch))


async def _test_chat_completions_multipart_applies_storage_subpath(tmp_path, monkeypatch) -> None:
    root = tmp_path / "ws"
    extra = tmp_path / "documents"
    project = extra / "ProjectA"
    root.mkdir()
    project.mkdir(parents=True)
    (project / "multipart.txt").write_text("multipart note", encoding="utf-8")
    monkeypatch.setenv(
        "UNIFLO_WEB_EXTRA_ROOTS",
        json.dumps([{"id": "docs", "label": "Docs", "path": str(extra)}]),
    )
    monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    loop = _CaptureAgentLoop(root)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        form = FormData()
        form.add_field("message", "list files")
        form.add_field("model", "uniflo")
        form.add_field("session_id", "storage-subpath-multipart")
        form.add_field("workspace_root_id", "docs")
        form.add_field("workspace_subpath", "ProjectA")
        form.add_field("files", b"hello", filename="note.txt", content_type="text/plain")
        async with ClientSession() as session:
            async with session.post(url, data=form) as resp:
                assert resp.status == 200
                await resp.read()
    finally:
        await runner.cleanup()
        monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    assert loop.last_kwargs is not None
    assert str(project) in loop.last_kwargs["runtime_context_lines"][0]
    listed = await loop.last_kwargs["tools"].execute("list_dir", {"path": "."})
    assert "multipart.txt" in listed


def test_chat_completions_rejects_invalid_storage_subpath(tmp_path, monkeypatch) -> None:
    asyncio.run(_test_chat_completions_rejects_invalid_storage_subpath(tmp_path, monkeypatch))


async def _test_chat_completions_rejects_invalid_storage_subpath(tmp_path, monkeypatch) -> None:
    root = tmp_path / "ws"
    extra = tmp_path / "documents"
    root.mkdir()
    extra.mkdir()
    (extra / "file.txt").write_text("not a directory", encoding="utf-8")
    monkeypatch.setenv(
        "UNIFLO_WEB_EXTRA_ROOTS",
        json.dumps([{"id": "docs", "label": "Docs", "path": str(extra)}]),
    )
    monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    loop = _CaptureAgentLoop(root)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        async with ClientSession() as session:
            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "messages": [{"role": "user", "content": "escape"}],
                    "workspace_root_id": "docs",
                    "workspace_subpath": "../escape",
                },
            ) as resp:
                assert resp.status == 400

            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "messages": [{"role": "user", "content": "missing"}],
                    "workspace_root_id": "docs",
                    "workspace_subpath": "missing",
                },
            ) as resp:
                assert resp.status == 404

            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "messages": [{"role": "user", "content": "file"}],
                    "workspace_root_id": "docs",
                    "workspace_subpath": "file.txt",
                },
            ) as resp:
                assert resp.status == 400
    finally:
        await runner.cleanup()
        monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)


def test_chat_completions_ignores_scope_when_workspace_search_disabled(tmp_path, monkeypatch) -> None:
    asyncio.run(_test_chat_completions_ignores_scope_when_workspace_search_disabled(tmp_path, monkeypatch))


async def _test_chat_completions_ignores_scope_when_workspace_search_disabled(tmp_path, monkeypatch) -> None:
    root = tmp_path / "ws"
    extra = tmp_path / "documents"
    root.mkdir()
    extra.mkdir()
    monkeypatch.setenv(
        "UNIFLO_WEB_EXTRA_ROOTS",
        json.dumps([{"id": "docs", "label": "Docs", "path": str(extra)}]),
    )
    monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    loop = _CaptureAgentLoop(root)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        async with ClientSession() as session:
            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "messages": [{"role": "user", "content": "no local search"}],
                    "enable_workspace_search": False,
                    "workspace_root_id": "docs",
                    "workspace_subpath": "../escape",
                },
            ) as resp:
                assert resp.status == 200
                await resp.read()
    finally:
        await runner.cleanup()
        monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    assert loop.last_kwargs is not None
    assert loop.last_kwargs["tools"] is None
    assert loop.last_kwargs["runtime_context_lines"] is None
    assert {"grep", "glob", "list_dir"}.issubset(loop.last_kwargs["disabled_tool_names"])


def test_chat_completions_passes_task_workspace_options(tmp_path) -> None:
    asyncio.run(_test_chat_completions_passes_task_workspace_options(tmp_path))


async def _test_chat_completions_passes_task_workspace_options(tmp_path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    loop = _CaptureAgentLoop(root)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    workspace = app["workspace_service"].create(
        title="Proposal",
        goal="Draft proposal",
        user_input="draft proposal",
        status="active",
        session_key="api:workspace-chat",
    )
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        async with ClientSession() as session:
            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "messages": [{"role": "user", "content": "continue"}],
                    "workspace_id": workspace.id,
                    "record_runs_in_workspace": False,
                    "task_workspace_mode": True,
                    "session_id": "workspace-chat",
                },
            ) as resp:
                assert resp.status == 200
                payload = await resp.json()
    finally:
        await runner.cleanup()

    assert loop.last_kwargs is not None
    assert loop.last_kwargs["workspace_id"] == workspace.id
    assert loop.last_kwargs["omit_workspace_run_ledger"] is True
    assert loop.last_kwargs["force_task_workspace"] is True
    assert loop.last_kwargs["session_key"] == f"workspace:{workspace.id}"
    assert payload["choices"][0]["message"]["uniflo_task_workspace_id"] == workspace.id


async def _test_chat_completions_uses_storage_root_tools_in_agent_runner(tmp_path, monkeypatch) -> None:
    workspace = tmp_path / "ws"
    extra = tmp_path / "documents"
    workspace.mkdir()
    extra.mkdir()
    target = extra / "__missing__.txt"
    monkeypatch.setenv(
        "UNIFLO_WEB_EXTRA_ROOTS",
        json.dumps([{"id": "docs", "label": "Docs", "path": str(extra)}]),
    )
    monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    provider = _ReadFileProvider(str(target))
    loop = AgentLoop(
        bus=MessageBus(),
        provider=provider,
        workspace=workspace,
        max_iterations=3,
    )
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        async with ClientSession() as session:
            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "messages": [{"role": "user", "content": "read missing file"}],
                    "workspace_root_id": "docs",
                    "session_id": "storage-root-runner",
                },
            ) as resp:
                body = await resp.text()
                assert resp.status == 200
    finally:
        await runner.cleanup()
        monkeypatch.setattr(server_mod, "_EXTRA_ROOTS_CACHE", None)

    assert "File not found" in body
    assert "outside allowed directory" not in body
    assert str(extra).replace("\\", "/") in str(provider.calls[0]).replace("\\\\", "/").replace("\\", "/")


def test_stream_progress_only_turn_still_emits_final_content(tmp_path) -> None:
    asyncio.run(_test_stream_progress_only_turn_still_emits_final_content(tmp_path))


async def _test_stream_progress_only_turn_still_emits_final_content(tmp_path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    app = create_app(
        _ProgressOnlyFinalFakeAgentLoop(root),
        model_name="uniflo",
        request_timeout=60.0,
    )
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        url = f"http://127.0.0.1:{port}/v1/chat/completions"
        async with ClientSession() as session:
            async with session.post(
                url,
                json={
                    "model": "uniflo",
                    "stream": True,
                    "messages": [{"role": "user", "content": "hi"}],
                    "session_id": "progress-only-final",
                },
            ) as resp:
                assert resp.status == 200
                body = await resp.read()
    finally:
        await runner.cleanup()

    text = body.decode("utf-8", errors="replace")
    assert "qa_progress_before_final" in text
    assert "need visible final" in text
    assert "[DONE]" in text


def test_get_chat_session_snapshot_is_read_only(tmp_path) -> None:
    asyncio.run(_test_get_chat_session_snapshot_is_read_only(tmp_path))


async def _test_get_chat_session_snapshot_is_read_only(tmp_path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    loop = _FakeAgentLoop(root)
    session = loop.sessions.get_or_create("api:resume-1")
    session.add_message("user", "hello")
    session.metadata["pending_user_turn"] = True
    session.metadata["runtime_checkpoint"] = {
        "phase": "streaming",
        "assistant_message": {"role": "assistant", "content": "partial"},
    }
    loop.sessions.save(session)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        async with ClientSession() as client:
            async with client.get(f"http://127.0.0.1:{port}/api/chat/sessions/resume-1") as resp:
                assert resp.status == 200
                payload = await resp.json()
    finally:
        await runner.cleanup()

    assert payload["status"] == "streaming"
    assert payload["messages"][0]["content"] == "hello"
    assert payload["metadata"]["runtime_checkpoint"]["assistant_message"]["content"] == "partial"
    reloaded = loop.sessions.get_or_create("api:resume-1")
    assert reloaded.metadata["runtime_checkpoint"]["assistant_message"]["content"] == "partial"
    assert reloaded.metadata["pending_user_turn"] is True


def test_streaming_content_delta_writes_runtime_checkpoint(tmp_path) -> None:
    asyncio.run(_test_streaming_content_delta_writes_runtime_checkpoint(tmp_path))


async def _test_streaming_content_delta_writes_runtime_checkpoint(tmp_path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    loop = _FakeAgentLoop(root)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        async with ClientSession() as client:
            async with client.post(
                f"http://127.0.0.1:{port}/v1/chat/completions",
                json={
                    "model": "uniflo",
                    "stream": True,
                    "messages": [{"role": "user", "content": "hi"}],
                    "session_id": "draft-1",
                },
            ) as resp:
                assert resp.status == 200
                await resp.read()
    finally:
        await runner.cleanup()

    session = loop.sessions.get_or_create("api:draft-1")
    assert session.metadata["runtime_checkpoint"]["phase"] == "streaming"
    assert session.metadata["runtime_checkpoint"]["assistant_message"]["content"] == "AB"


def test_client_disconnect_does_not_cancel_chat_turn(tmp_path) -> None:
    asyncio.run(_test_client_disconnect_does_not_cancel_chat_turn(tmp_path))


async def _test_client_disconnect_does_not_cancel_chat_turn(tmp_path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    loop = _SlowFakeAgentLoop(root)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        async with ClientSession() as client:
            resp = await client.post(
                f"http://127.0.0.1:{port}/v1/chat/completions",
                json={
                    "model": "uniflo",
                    "stream": True,
                    "messages": [{"role": "user", "content": "hi"}],
                    "session_id": "disconnect-1",
                },
            )
            assert resp.status == 200
            await resp.content.read(20)
            resp.close()
            await asyncio.wait_for(loop.done.wait(), timeout=2)
    finally:
        await runner.cleanup()

    session = loop.sessions.get_or_create("api:disconnect-1")
    assert session.messages[-1]["role"] == "assistant"
    assert session.messages[-1]["content"] == "draft final"
    assert "cancelled" not in session.metadata


def test_client_disconnect_drops_late_sse_events_without_cancelling(tmp_path) -> None:
    asyncio.run(_test_client_disconnect_drops_late_sse_events_without_cancelling(tmp_path))


async def _test_client_disconnect_drops_late_sse_events_without_cancelling(tmp_path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    loop = _NoisyAfterDisconnectFakeAgentLoop(root)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        async with ClientSession() as client:
            resp = await client.post(
                f"http://127.0.0.1:{port}/v1/chat/completions",
                json={
                    "model": "uniflo",
                    "stream": True,
                    "messages": [{"role": "user", "content": "hi"}],
                    "session_id": "disconnect-noisy-1",
                },
            )
            assert resp.status == 200
            await resp.content.read(20)
            resp.close()
            await asyncio.wait_for(loop.done.wait(), timeout=3)
    finally:
        await runner.cleanup()

    assert app["_chat_stream_metrics"]["dropped_after_disconnect"] > 0
    session = loop.sessions.get_or_create("api:disconnect-noisy-1")
    assert session.messages[-1]["role"] == "assistant"
    assert "cancelled" not in session.metadata


def test_explicit_cancel_marks_session_cancelled(tmp_path) -> None:
    asyncio.run(_test_explicit_cancel_marks_session_cancelled(tmp_path))


async def _test_explicit_cancel_marks_session_cancelled(tmp_path) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    loop = _SlowFakeAgentLoop(root)
    app = create_app(loop, model_name="uniflo", request_timeout=60.0)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    try:
        port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        async with ClientSession() as client:
            resp = await client.post(
                f"http://127.0.0.1:{port}/v1/chat/completions",
                json={
                    "model": "uniflo",
                    "stream": True,
                    "messages": [{"role": "user", "content": "hi"}],
                    "session_id": "cancel-1",
                },
            )
            assert resp.status == 200
            await asyncio.sleep(0.05)
            async with client.post(f"http://127.0.0.1:{port}/api/chat/sessions/cancel-1/cancel") as cancel_resp:
                payload = await cancel_resp.json()
            resp.close()
    finally:
        await runner.cleanup()

    assert payload["status"] == "cancelled"
    assert payload["metadata"]["cancelled"] is True
    session = loop.sessions.get_or_create("api:cancel-1")
    assert session.metadata["cancelled"] is True
    assert "pending_user_turn" not in session.metadata
    assert "runtime_checkpoint" not in session.metadata
