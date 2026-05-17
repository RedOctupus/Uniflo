"""Tests for workspace semantic search: candidate collection and LLM rerank parsing."""

from __future__ import annotations

import json
import re

import pytest

from uniflo.providers.base import LLMResponse
from uniflo.utils.semantic_rerank import (
    _parse_rerank_array,
    heuristic_rank_candidates,
    rerank_candidates_by_llm,
    select_shallow_path_candidates,
)
from uniflo.utils.workspace_search_candidates import (
    coarse_query_tokens,
    collect_candidates,
    parse_semantic_exts_query,
    read_file_preview,
    read_file_preview_head,
)


def test_coarse_query_tokens_cjk_bigrams() -> None:
    toks = coarse_query_tokens("数据库学习资料")
    assert "数据库学习资料" in toks or "数据库" in toks
    assert any(len(t) == 2 for t in toks)


def test_collect_mtime_fallback_without_name_match(tmp_path) -> None:
    root = tmp_path / "r"
    (root / "misc").mkdir(parents=True)
    (root / "misc" / "a1b2c3.md").write_text("unrelated body", encoding="utf-8")
    cands, _, _ = collect_candidates(
        root,
        "zz_nonexistent_token_xyz",
        max_candidates=50,
        mtime_fallback=True,
        mtime_fallback_min=1,
    )
    rels = {c["rel_posix"].replace("\\", "/") for c in cands}
    assert "misc/a1b2c3.md" in rels


def test_collect_candidates_or_token_and_extension(tmp_path) -> None:
    root = tmp_path / "r"
    (root / "docs" / "mysql").mkdir(parents=True)
    (root / "docs" / "mysql" / "notes.md").write_text("# MySQL", encoding="utf-8")
    (root / "logs").mkdir(parents=True)
    (root / "logs" / "mysql_error.log").write_text("ERR", encoding="utf-8")
    (root / "x.txt").write_text("hi", encoding="utf-8")

    cands, scanned, trunc = collect_candidates(root, "mysql", max_candidates=50)
    rels = {c["rel_posix"].replace("\\", "/") for c in cands}
    assert "docs/mysql/notes.md" in rels
    assert not any("mysql_error.log" in c["rel_posix"] for c in cands)
    assert "x.txt" not in rels
    assert scanned > 0
    assert isinstance(trunc, bool)


def test_collect_two_phase_path_match(tmp_path) -> None:
    """Filename lacks token; relative path contains token (phase 2)."""
    root = tmp_path / "r"
    (root / "mysql_intro").mkdir(parents=True)
    (root / "mysql_intro" / "report.md").write_text("x", encoding="utf-8")
    cands, _, _ = collect_candidates(root, "mysql", max_candidates=50)
    rels = {c["rel_posix"].replace("\\", "/") for c in cands}
    assert "mysql_intro/report.md" in rels


def test_collect_skips_blacklisted_dirs(tmp_path) -> None:
    root = tmp_path / "r"
    (root / "node_modules" / "pkg").mkdir(parents=True)
    (root / "node_modules" / "pkg" / "mysql.md").write_text("x", encoding="utf-8")
    (root / "good").mkdir(parents=True)
    (root / "good" / "mysql.md").write_text("x", encoding="utf-8")
    cands, _, _ = collect_candidates(root, "mysql", max_candidates=50)
    rels = {c["rel_posix"].replace("\\", "/") for c in cands}
    assert "good/mysql.md" in rels
    assert not any("node_modules" in c["rel_posix"].replace("\\", "/") for c in cands)


def test_collect_max_candidates_truncates(tmp_path) -> None:
    root = tmp_path / "r"
    root.mkdir(parents=True, exist_ok=True)
    for i in range(80):
        (root / f"mysql{i}.md").write_text("x", encoding="utf-8")
    cands, _, trunc = collect_candidates(root, "mysql", max_candidates=5)
    assert len(cands) == 5
    assert trunc is True


def test_parse_semantic_exts_query() -> None:
    assert parse_semantic_exts_query(None) is None
    assert parse_semantic_exts_query("  ") is None
    inter = parse_semantic_exts_query("pdf, MD,unknown")
    assert inter == frozenset({".pdf", ".md"})


def test_collect_respects_allowed_suffixes(tmp_path) -> None:
    root = tmp_path / "r"
    root.mkdir(parents=True, exist_ok=True)
    (root / "mysql.pdf").write_bytes(b"%PDF-1.4\n")
    (root / "mysql.md").write_text("x", encoding="utf-8")
    allow = parse_semantic_exts_query("pdf")
    assert allow is not None
    cands, _, _ = collect_candidates(root, "mysql", allowed_suffixes=allow, max_candidates=50)
    names = {c["name"] for c in cands}
    assert "mysql.pdf" in names
    assert "mysql.md" not in names


def test_read_file_preview_md(tmp_path) -> None:
    p = tmp_path / "a.md"
    p.write_text("hello " * 200, encoding="utf-8")
    prev = read_file_preview(p, max_chars=50)
    assert "hello" in prev
    assert len(prev) <= 50


def test_read_file_preview_head_bytes(tmp_path) -> None:
    p = tmp_path / "b.txt"
    p.write_text("hello\nworld\n" + "x" * 2000, encoding="utf-8")
    prev = read_file_preview_head(p, max_bytes=20)
    assert "hello" in prev
    assert len(prev.encode("utf-8")) <= 24


def test_select_shallow_path_candidates_order() -> None:
    c = [
        {"rel_posix": "a/b/c/d.md", "name": "d.md"},
        {"rel_posix": "z.md", "name": "z.md"},
    ]
    out = select_shallow_path_candidates(c, limit=30)
    assert out[0]["rel_posix"] == "z.md"


class _MockProviderRerank:
    async def chat_with_retry(self, messages, **kwargs):  # type: ignore[no-untyped-def]
        # Indices follow ``select_shallow_path_candidates`` order (shorter ``rel_posix`` first).
        body = (
            '[{"index": 0, "relevance_score": 9, "reason": "更像教程"},'
            ' {"index": 1, "relevance_score": 4, "reason": "日志"}]'
        )
        return LLMResponse(content=body, finish_reason="stop")


class _MockProviderRerankReasoningOnly:
    async def chat_with_retry(self, messages, **kwargs):  # type: ignore[no-untyped-def]
        body = '[{"index": 0, "relevance_score": 8, "reason": "ok"}]'
        return LLMResponse(content=None, reasoning_content=body, finish_reason="stop")


@pytest.mark.asyncio
async def test_rerank_candidates_by_llm_orders_by_score() -> None:
    cands = [
        {
            "abs_path": "/a/b/c/0.log",
            "rel_posix": "a/b/c/0.log",
            "name": "0.log",
            "size": 1,
            "mtime": 1,
            "preview": "ERROR stack",
        },
        {
            "abs_path": "/a/1.md",
            "rel_posix": "z/1.md",
            "name": "1.md",
            "size": 2,
            "mtime": 2,
            "preview": "MySQL 入门教程",
        },
    ]
    prov = _MockProviderRerank()
    out = await rerank_candidates_by_llm(prov, "m1", "数据库学习", cands, top_k=10)
    assert out["warning"] is None
    assert len(out["items"]) == 2
    assert out["items"][0]["path"] == "z/1.md"
    assert out["items"][0]["relevance_score"] == 9
    assert out["items"][1]["path"] == "a/b/c/0.log"


@pytest.mark.asyncio
async def test_rerank_uses_reasoning_content_when_content_empty() -> None:
    cands = [
        {
            "abs_path": "/a/1.md",
            "rel_posix": "1.md",
            "name": "1.md",
            "size": 1,
            "mtime": 1,
            "preview": "notes",
        },
    ]
    out = await rerank_candidates_by_llm(_MockProviderRerankReasoningOnly(), "m", "notes", cands, top_k=5)
    assert out["warning"] is None
    assert len(out["items"]) == 1
    assert out["items"][0]["relevance_score"] == 8


@pytest.mark.asyncio
async def test_rerank_payload_at_most_thirty_rows() -> None:
    class Cap:
        sent_user: str | None = None

        async def chat_with_retry(self, messages, **kwargs):  # type: ignore[no-untyped-def]
            Cap.sent_user = messages[1]["content"]
            return LLMResponse(content="[]", finish_reason="stop")

    prov = Cap()
    cands = []
    for i in range(40):
        rel = f"d{i}/" + ("sub/" * i) + f"f{i}.md"
        cands.append(
            {
                "abs_path": f"/x/{rel}",
                "rel_posix": rel,
                "name": f"f{i}.md",
                "size": 1,
                "mtime": 1,
                "preview": "p",
            }
        )
    await rerank_candidates_by_llm(prov, "m", "q", cands, top_k=20)
    assert Cap.sent_user is not None
    m = re.search(r"候选文件列表：\s*(\[[\s\S]*\])", Cap.sent_user)
    assert m is not None
    arr = json.loads(m.group(1))
    assert isinstance(arr, list)
    assert len(arr) == 30


@pytest.mark.asyncio
async def test_rerank_fallback_on_bad_json() -> None:
    class Bad:
        async def chat_with_retry(self, messages, **kwargs):  # type: ignore[no-untyped-def]
            return LLMResponse(content="not json", finish_reason="stop")

    prov = Bad()
    cands = [
        {
            "abs_path": "/a/x.md",
            "rel_posix": "a/x.md",
            "name": "x.md",
            "size": 1,
            "mtime": 1,
            "preview": "",
        }
    ]
    out = await rerank_candidates_by_llm(prov, None, "数据库笔记", cands)
    assert out["warning"] is None
    assert len(out["items"]) == 1
    assert out["items"][0].get("relevance_score") is not None


def test_parse_rerank_wrapped_object() -> None:
    raw = '{"results":[{"index":1,"relevance_score":7,"reason":"ok"}]}'
    parsed = _parse_rerank_array(raw)
    assert parsed is not None
    assert parsed[0]["index"] == 1


def test_heuristic_rank_prefers_path_match() -> None:
    cands = [
        {
            "abs_path": "/a/old.log",
            "rel_posix": "logs/old.log",
            "name": "old.log",
            "size": 1,
            "mtime": 1,
            "preview": "error traceback",
        },
        {
            "abs_path": "/a/数据库学习笔记.md",
            "rel_posix": "学习/数据库学习笔记.md",
            "name": "数据库学习笔记.md",
            "size": 1,
            "mtime": 2,
            "preview": "# 第一章",
        },
    ]
    items = heuristic_rank_candidates("数据库学习资料", cands, top_k=2)
    assert items[0]["name"] == "数据库学习笔记.md"
