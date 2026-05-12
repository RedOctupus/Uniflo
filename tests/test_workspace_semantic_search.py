"""Tests for workspace semantic search: candidate collection and LLM rerank parsing."""

from __future__ import annotations

import json
import re

import pytest

from uniflo.providers.base import LLMResponse
from uniflo.utils.semantic_rerank import rerank_candidates_by_llm, select_shallow_path_candidates
from uniflo.utils.workspace_search_candidates import (
    collect_candidates,
    parse_semantic_exts_query,
    read_file_preview,
    read_file_preview_head,
)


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
    out = await rerank_candidates_by_llm(prov, None, "q", cands)
    assert out["warning"] == "json_parse_failed"
