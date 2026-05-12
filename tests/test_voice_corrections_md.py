"""Voice corrections markdown persistence (memory/VOICE_CORRECTIONS.md)."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest
from aiohttp.test_utils import make_mocked_request

from uniflo.agent.memory import (
    MAX_VOICE_CORRECTION_PAIRS,
    VOICE_CORRECTIONS_MARKER,
    MemoryStore,
)
from uniflo.api.server import (
    create_app,
    handle_voice_corrections_get,
    handle_voice_corrections_put,
)


def test_parse_format_roundtrip() -> None:
    pairs = [
        {"raw": "foo 错", "corrected": "foo 对", "ts": 1700000000001, "hits": 2},
        {"raw": "bar", "corrected": "baz", "ts": 1700000000000, "hits": 1},
    ]
    md = MemoryStore.format_voice_corrections_document(pairs)
    assert VOICE_CORRECTIONS_MARKER in md
    assert "```json" in md
    out = MemoryStore.parse_voice_corrections_document(md)
    assert len(out) == 2
    assert out[0]["raw"] == "foo 错"
    assert out[0]["hits"] == 2


def test_read_empty_file_returns_empty(tmp_path) -> None:
    workspace = tmp_path / "ws"
    store = MemoryStore(workspace)
    assert store.read_voice_corrections() == []


def test_write_read_roundtrip_disk(tmp_path) -> None:
    workspace = tmp_path / "ws"
    store = MemoryStore(workspace)
    n = store.write_voice_corrections(
        [{"raw": "a1", "corrected": "b1", "ts": 100, "hits": 1}]
    )
    assert n == 1
    assert store.voice_corrections_file.is_file()
    back = store.read_voice_corrections()
    assert len(back) == 1
    assert back[0]["raw"] == "a1"
    assert back[0]["corrected"] == "b1"


def test_write_caps_length(tmp_path) -> None:
    workspace = tmp_path / "ws"
    store = MemoryStore(workspace)
    lots = [
        {"raw": f"x{i}", "corrected": f"y{i}", "ts": i, "hits": 1}
        for i in range(MAX_VOICE_CORRECTION_PAIRS + 50)
    ]
    store.write_voice_corrections(lots)
    assert len(store.read_voice_corrections()) == MAX_VOICE_CORRECTION_PAIRS


@pytest.mark.asyncio
async def test_api_voice_corrections_get_put(tmp_path) -> None:
    workspace = tmp_path / "ws"
    app = create_app(SimpleNamespace(workspace=workspace))

    put_req = make_mocked_request(
        "PUT",
        "/api/voice-corrections",
        app=app,
        headers={"Content-Type": "application/json"},
    )
    put_req._readjson = asyncio.Future()
    put_req._readjson.set_result(
        {
            "pairs": [
                {"raw": "识别", "corrected": "改正", "ts": 4242, "hits": 1},
            ]
        }
    )

    async def _json():
        return put_req._readjson.result()

    put_req.json = _json  # type: ignore[method-assign]

    put_resp = await handle_voice_corrections_put(put_req)
    assert put_resp.status == 200
    body = json.loads(put_resp.text)
    assert body.get("ok") is True
    assert body.get("count") == 1

    get_req = make_mocked_request("GET", "/api/voice-corrections", app=app)
    get_resp = await handle_voice_corrections_get(get_req)
    assert get_resp.status == 200
    data = json.loads(get_resp.text)
    assert len(data["pairs"]) == 1
    assert data["pairs"][0]["raw"] == "识别"
    assert data["pairs"][0]["corrected"] == "改正"

    md_path = workspace / "memory" / "VOICE_CORRECTIONS.md"
    assert md_path.is_file()
    text = md_path.read_text(encoding="utf-8")
    assert VOICE_CORRECTIONS_MARKER in text
