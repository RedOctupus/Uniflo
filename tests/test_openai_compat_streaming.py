"""openai_compat chat_stream：增量下发与聚合兜底（DeepSeek / OpenAI 兼容）。"""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from uniflo.providers.openai_compat_provider import OpenAICompatProvider
from uniflo.providers.registry import find_by_name


class _AsyncChunkStream:
    def __init__(self, chunks: list[object]) -> None:
        self._chunks = chunks
        self._i = 0

    def __aiter__(self) -> _AsyncChunkStream:
        return self

    async def __anext__(self) -> object:
        if self._i >= len(self._chunks):
            raise StopAsyncIteration
        c = self._chunks[self._i]
        self._i += 1
        return c


@pytest.fixture
def deepseek_provider() -> OpenAICompatProvider:
    spec = find_by_name("deepseek")
    assert spec is not None
    return OpenAICompatProvider(
        api_key="sk-test",
        api_base="https://api.deepseek.com",
        default_model="deepseek-chat",
        spec=spec,
    )


@pytest.mark.asyncio
async def test_chat_stream_multiple_string_deltas(deepseek_provider: OpenAICompatProvider) -> None:
    chunks = [
        {"choices": [{"delta": {"content": "Hel"}, "finish_reason": None}]},
        {"choices": [{"delta": {"content": "lo"}, "finish_reason": None}]},
    ]
    deepseek_provider._client.chat.completions.create = AsyncMock(
        return_value=_AsyncChunkStream(chunks),
    )
    out_deltas: list[str] = []

    async def on_content_delta(t: str) -> None:
        out_deltas.append(t)

    await deepseek_provider.chat_stream(
        messages=[{"role": "user", "content": "hi"}],
        model="deepseek-chat",
        on_content_delta=on_content_delta,
    )
    assert out_deltas == ["Hel", "lo"]


@pytest.mark.asyncio
async def test_chat_stream_list_content_fragments(deepseek_provider: OpenAICompatProvider) -> None:
    """delta.content 为 list（OpenAI 多模态片段）时应拼接后增量下发。"""
    chunks = [
        {
            "choices": [
                {
                    "delta": {"content": [{"type": "text", "text": "ab"}]},
                    "finish_reason": None,
                },
            ],
        },
    ]
    deepseek_provider._client.chat.completions.create = AsyncMock(
        return_value=_AsyncChunkStream(chunks),
    )
    acc: list[str] = []

    async def on_content_delta(t: str) -> None:
        acc.append(t)

    await deepseek_provider.chat_stream(
        messages=[{"role": "user", "content": "hi"}],
        model="deepseek-chat",
        on_content_delta=on_content_delta,
    )
    assert acc == ["ab"]


@pytest.mark.asyncio
async def test_chat_stream_reasoning_and_content(deepseek_provider: OpenAICompatProvider) -> None:
    chunks = [
        {"choices": [{"delta": {"reasoning_content": "think1"}, "finish_reason": None}]},
        {"choices": [{"delta": {"content": "Ans"}, "finish_reason": None}]},
    ]
    deepseek_provider._client.chat.completions.create = AsyncMock(
        return_value=_AsyncChunkStream(chunks),
    )
    contents: list[str] = []
    reasons: list[str] = []

    async def on_content_delta(t: str) -> None:
        contents.append(t)

    async def on_reasoning_delta(t: str) -> None:
        reasons.append(t)

    await deepseek_provider.chat_stream(
        messages=[{"role": "user", "content": "hi"}],
        model="deepseek-chat",
        on_content_delta=on_content_delta,
        on_reasoning_delta=on_reasoning_delta,
    )
    assert reasons == ["think1"]
    assert contents == ["Ans"]


@pytest.mark.asyncio
async def test_chat_stream_dict_chunks(deepseek_provider: OpenAICompatProvider) -> None:
    chunks = [
        {"choices": [{"delta": {"content": "p1"}}]},
        {"choices": [{"delta": {"content": "p2"}}]},
    ]
    deepseek_provider._client.chat.completions.create = AsyncMock(
        return_value=_AsyncChunkStream(chunks),
    )
    acc: list[str] = []

    async def on_content_delta(t: str) -> None:
        acc.append(t)

    await deepseek_provider.chat_stream(
        messages=[{"role": "user", "content": "hi"}],
        model="deepseek-chat",
        on_content_delta=on_content_delta,
    )
    assert acc == ["p1", "p2"]


@pytest.mark.asyncio
async def test_chat_stream_usage_only_chunk_no_spurious_content(deepseek_provider: OpenAICompatProvider) -> None:
    chunks = [
        {"choices": [], "usage": {"prompt_tokens": 1, "completion_tokens": 0, "total_tokens": 1}},
    ]
    deepseek_provider._client.chat.completions.create = AsyncMock(
        return_value=_AsyncChunkStream(chunks),
    )
    acc: list[str] = []

    async def on_content_delta(t: str) -> None:
        acc.append(t)

    res = await deepseek_provider.chat_stream(
        messages=[{"role": "user", "content": "hi"}],
        model="deepseek-chat",
        on_content_delta=on_content_delta,
    )
    assert acc == []
    assert res.content is None or res.content == ""
