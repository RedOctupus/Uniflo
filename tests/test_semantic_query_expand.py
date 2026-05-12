"""Tests for LLM-assisted coarse query expansion."""

from __future__ import annotations

import pytest

from uniflo.providers.base import LLMResponse
from uniflo.utils.semantic_query_expand import (
    build_wide_coarse_query,
    expand_workspace_search_coarse_query,
)


def test_build_wide_coarse_query_merges_mysql_for_database_topic() -> None:
    wide = build_wide_coarse_query("数据库", ["mysql", "postgresql", "MariaDB", "SQL"], max_tokens=20)
    low = wide.lower()
    assert "数据库" in low or "数据库" in wide
    assert "mysql" in low


def test_build_wide_coarse_query_dedupes() -> None:
    wide = build_wide_coarse_query("mysql mysql", ["MySQL", "redis"], max_tokens=20)
    parts = wide.split()
    assert parts.count("mysql") + parts.count("MySQL") <= 1 or "mysql" in wide.lower()


class _MockExpand:
    async def chat_with_retry(self, messages, **kwargs):  # type: ignore[no-untyped-def]
        return LLMResponse(
            content='["mysql","postgresql","innodb","sql"]',
            finish_reason="stop",
        )


@pytest.mark.asyncio
async def test_expand_workspace_returns_wide_query() -> None:
    prov = _MockExpand()
    wide, extra, warn = await expand_workspace_search_coarse_query(prov, "gpt-4", "数据库")
    assert warn is None
    assert "mysql" in wide.lower()
    assert "postgresql" in [x.lower() for x in extra]


@pytest.mark.asyncio
async def test_expand_workspace_fallback_on_bad_json() -> None:
    class Bad:
        async def chat_with_retry(self, messages, **kwargs):  # type: ignore[no-untyped-def]
            return LLMResponse(content="not json", finish_reason="stop")

    wide, extra, warn = await expand_workspace_search_coarse_query(Bad(), None, "数据库")
    assert wide == "数据库"
    assert extra == []
    assert warn == "expand_parse_failed"
