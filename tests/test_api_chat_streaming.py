"""API 流式 SSE：校验 progress / thinking / content 字段出现在响应体中。"""

from __future__ import annotations

import pytest
from aiohttp import web, ClientSession

from uniflo.api.server import create_app
from uniflo.bus.events import OutboundMessage


class _FakeAgentLoop:
    def __init__(self, root) -> None:
        self.workspace = root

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

@pytest.mark.asyncio
async def test_chat_completions_stream_includes_progress_thinking_content(tmp_path) -> None:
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
