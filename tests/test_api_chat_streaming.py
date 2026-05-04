"""API 流式 SSE：校验 progress / thinking / content 字段出现在响应体中。"""

from __future__ import annotations

import asyncio

from aiohttp import web, ClientSession

from uniflo.api.server import create_app
from uniflo.bus.events import OutboundMessage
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
