"""Smoke tests for intent, cleaning, and enrichment helpers."""

from __future__ import annotations

from intent import need_web_search
from clean_content import clean_search_content
from web_enrichment import strip_message_time_in_completion_payload


def test_need_web_search_weather() -> None:
    assert need_web_search("北京明天天气怎么样") is True


def test_need_web_search_neutral() -> None:
    assert need_web_search("你好") is False


def test_clean_search_content() -> None:
    raw = "foo   bar\n\n\nbaz 点击查看更多详情"
    out = clean_search_content(raw)
    assert "foo" in out and "bar" in out
    assert "点击查看" not in out


def test_strip_message_time() -> None:
    obj, ch = strip_message_time_in_completion_payload(
        {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "[Message Time: 2025-01-01T00:00:00]\nhi",
                    }
                }
            ]
        }
    )
    assert ch is True
    assert obj["choices"][0]["message"]["content"] == "hi"
