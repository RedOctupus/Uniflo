"""Tests for OpenAI-compatible tool message chain repair."""

from uniflo.providers.base import LLMProvider


def _tc(call_id: str, name: str = "exec") -> dict:
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": "{}"},
    }


def test_repair_drops_leading_orphan_tool():
    bad = [
        {"role": "tool", "tool_call_id": "x", "name": "t", "content": "orphan"},
        {"role": "user", "content": "hi"},
    ]
    fixed = LLMProvider._repair_openai_tool_message_chain(bad)
    assert fixed == [{"role": "user", "content": "hi"}]


def test_repair_backfills_missing_tool_before_user():
    bad = [
        {"role": "assistant", "content": None, "tool_calls": [_tc("a1", "read_file"), _tc("a2", "exec")]},
        {"role": "tool", "tool_call_id": "a1", "name": "read_file", "content": "ok"},
        {"role": "user", "content": "continue"},
    ]
    fixed = LLMProvider._repair_openai_tool_message_chain(bad)
    assert len(fixed) == 4
    assert fixed[0]["role"] == "assistant"
    assert fixed[1]["role"] == "tool" and fixed[1]["tool_call_id"] == "a1"
    assert fixed[2]["role"] == "tool" and fixed[2]["tool_call_id"] == "a2"
    assert fixed[2]["content"] == LLMProvider._TOOL_CHAIN_PLACEHOLDER
    assert fixed[3]["role"] == "user"


def test_repair_idempotent_on_valid_chain():
    good = [
        {"role": "assistant", "content": None, "tool_calls": [_tc("c1")]},
        {"role": "tool", "tool_call_id": "c1", "name": "exec", "content": "done"},
        {"role": "user", "content": "next"},
    ]
    once = LLMProvider._repair_openai_tool_message_chain(good)
    twice = LLMProvider._repair_openai_tool_message_chain(once)
    assert once == twice


def test_repair_flushes_trailing_incomplete_assistant_tools():
    bad = [
        {"role": "assistant", "content": None, "tool_calls": [_tc("z1")]},
    ]
    fixed = LLMProvider._repair_openai_tool_message_chain(bad)
    assert len(fixed) == 2
    assert fixed[1]["role"] == "tool" and fixed[1]["tool_call_id"] == "z1"

