"""Regression: token estimation must not raise on odd persisted session shapes."""

from __future__ import annotations

from datetime import datetime

from uniflo.utils.helpers import estimate_message_tokens


def test_estimate_message_tokens_nonserializable_tool_calls() -> None:
    msg = {
        "role": "assistant",
        "content": "ok",
        "tool_calls": [{"id": "c1", "nasty": datetime(2024, 1, 1)}],
    }
    n = estimate_message_tokens(msg)
    assert isinstance(n, int)
    assert n >= 4


def test_estimate_message_tokens_nonserializable_content_block() -> None:
    msg = {
        "role": "user",
        "content": [{"type": "weird", "x": object()}],
    }
    n = estimate_message_tokens(msg)
    assert isinstance(n, int)
    assert n >= 4
