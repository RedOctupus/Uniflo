"""LLM-based reranking of workspace search candidates using file path + text previews."""

from __future__ import annotations

import asyncio
import json
import re
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from loguru import logger

from uniflo.utils.llm_response_text import assistant_text_for_parse, extract_json_array_blob
from uniflo.utils.workspace_search_candidates import coarse_query_tokens, read_file_preview_head

if TYPE_CHECKING:
    from uniflo.providers.base import LLMProvider

try:
    import json_repair
except ImportError:  # pragma: no cover
    json_repair = None  # type: ignore[misc, assignment]

__all__ = (
    "attach_previews_to_candidates",
    "heuristic_rank_candidates",
    "rerank_candidates_by_llm",
    "select_rank_pool",
    "select_shallow_path_candidates",
    "stable_fallback_items",
)

_SYSTEM_PROMPT = """你是一个文件搜索助手。用户会给出一个自然语言查询，你需要从给定的候选文件列表中选出与查询最相关的一批文件，并按照相关度从高到低排序。

每个候选文件会提供：
- 文件路径（相对根目录）
- 文件类型（扩展名）
- 文件内容的开头片段（摘要；可能仅为文件头的短片段或二进制文件头，请更多依赖路径与扩展名判断）

请注意：
- 用户查询可能是模糊的自然语言，如「找数据库学习资料」，你应该优先推荐内容包含教程、笔记、教材等学习性质的文件，而非运行日志或错误报告。
- 如果文件摘要虽包含查询关键词但实际是日志（如大量时间戳、错误堆栈），请降低其相关性。
- 对于内容几乎空白的文件，仅根据文件名与路径判断。
- 考虑文件类型：.md、.pdf、.docx 等通常更可能是资料；.log、.conf、.json 通常不是学习资料（但若查询明确要配置则例外）。

必须只返回一个 JSON 数组，每个元素是一个对象，包含以下字段：
- "index": 候选列表中的序号 (integer，从 0 开始)
- "relevance_score": 1-10 的整数，10 为最相关
- "reason": 简短中文解释（15 字以内）

按 relevance_score 从高到低排序输出数组。只返回 JSON 数组，不要其他文字、不要 Markdown 围栏。

示例（仅格式参考）：[{"index":0,"relevance_score":9,"reason":"路径含数据库笔记"}]"""

_DOC_EXT_BOOST = frozenset({".md", ".pdf", ".docx", ".pptx", ".xlsx", ".txt", ".csv"})
_JUNK_EXT = frozenset({".log", ".tmp", ".lock"})


def _strip_json_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
        if "```" in t:
            t = t.split("```", 1)[0]
    return t.strip()


def _normalize_rerank_rows(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, dict):
        for key in ("results", "rankings", "files", "items", "data", "candidates"):
            inner = data.get(key)
            if isinstance(inner, list):
                data = inner
                break
        else:
            return []
    if not isinstance(data, list):
        return []
    out: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            idx = int(item.get("index", item.get("i", -1)))
        except (TypeError, ValueError):
            continue
        try:
            score = int(item.get("relevance_score", item.get("score", 0)))
        except (TypeError, ValueError):
            score = 0
        score = max(1, min(10, score))
        reason = str(item.get("reason", item.get("explanation", ""))).strip()[:80]
        out.append({"index": idx, "relevance_score": score, "reason": reason})
    return out


def _parse_rerank_regex_fallback(raw: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[int] = set()
    patterns = (
        r'"index"\s*:\s*(\d+)\s*,\s*"relevance_score"\s*:\s*(\d+)',
        r'"relevance_score"\s*:\s*(\d+)\s*,\s*"index"\s*:\s*(\d+)',
        r"index['\"]?\s*[:=]\s*(\d+)[\s\S]{0,120}?relevance_score['\"]?\s*[:=]\s*(\d+)",
    )
    for pat in patterns:
        for m in re.finditer(pat, raw, flags=re.IGNORECASE):
            if pat.startswith(r'"relevance'):
                score, idx = int(m.group(1)), int(m.group(2))
            else:
                idx, score = int(m.group(1)), int(m.group(2))
            if idx in seen:
                continue
            seen.add(idx)
            out.append(
                {
                    "index": idx,
                    "relevance_score": max(1, min(10, score)),
                    "reason": "",
                }
            )
    return out


def _parse_rerank_array(raw: str) -> list[dict[str, Any]] | None:
    text = extract_json_array_blob(_strip_json_fences(raw))
    if not text:
        return None
    data: Any = None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        if json_repair is not None:
            try:
                data = json_repair.loads(text)
            except Exception:
                data = None
    rows = _normalize_rerank_rows(data) if data is not None else []
    if not rows:
        rows = _parse_rerank_regex_fallback(raw)
    return rows if rows else None


def _candidate_token_score(c: dict[str, Any], tokens: list[str], *, q_lower: str) -> int:
    path = str(c.get("rel_posix", "")).lower()
    name = str(c.get("name", "")).lower()
    preview = str(c.get("preview", "")).lower()
    hay = f"{path} {name} {preview}"
    score = 0
    if q_lower and len(q_lower) >= 2 and q_lower in hay:
        score += 20
    for tok in tokens:
        if tok in path:
            score += 10
        elif tok in name:
            score += 7
        elif tok in preview:
            score += 4
    ext = Path(name).suffix.lower()
    if ext in _DOC_EXT_BOOST:
        score += 2
    if ext in _JUNK_EXT:
        score -= 8
    if any(x in hay for x in ("教程", "笔记", "学习", "教材", "course", "lecture", "tutorial")):
        score += 3
    if any(x in hay for x in ("error", "traceback", "exception", "failed", "日志")):
        score -= 4
    return score


def heuristic_rank_candidates(
    query: str,
    candidates: list[dict[str, Any]],
    *,
    top_k: int = 20,
) -> list[dict[str, Any]]:
    """Score candidates by query tokens in path/name/preview when LLM JSON parsing fails."""
    if not candidates:
        return []
    q_lower = (query or "").strip().lower()
    tokens = coarse_query_tokens(query)

    def sort_key(c: dict[str, Any]) -> tuple[int, int, int, str]:
        rel = str(c.get("rel_posix", ""))
        tok_s = _candidate_token_score(c, tokens, q_lower=q_lower)
        depth = len(rel.split("/"))
        return (tok_s, -depth, int(c.get("mtime", 0)), rel)

    ranked = sorted(candidates, key=sort_key, reverse=True)
    out: list[dict[str, Any]] = []
    for c in ranked[:top_k]:
        tok_s = _candidate_token_score(c, tokens, q_lower=q_lower)
        rel_score = max(1, min(10, 3 + tok_s // 4))
        out.append(
            {
                "path": c["rel_posix"],
                "name": c["name"],
                "size": c["size"],
                "mtime": c["mtime"],
                "relevance_score": rel_score,
                "reason": "路径/摘要匹配" if tok_s > 0 else "最近修改",
            }
        )
    return out


def _items_from_parsed(
    parsed: list[dict[str, Any]],
    pool: list[dict[str, Any]],
    *,
    top_k: int,
) -> list[dict[str, Any]]:
    parsed.sort(key=lambda x: (-int(x["relevance_score"]), int(x["index"])))
    n = len(pool)
    items: list[dict[str, Any]] = []
    seen_idx: set[int] = set()
    for row in parsed:
        if len(items) >= top_k:
            break
        idx = int(row["index"])
        if idx < 0 or idx >= n or idx in seen_idx:
            continue
        seen_idx.add(idx)
        base = pool[idx]
        items.append(
            {
                "path": base["rel_posix"],
                "name": base["name"],
                "size": base["size"],
                "mtime": base["mtime"],
                "relevance_score": row["relevance_score"],
                "reason": row.get("reason") or "",
            }
        )
    return items


def _squash_preview(text: str, *, max_len: int = 200) -> str:
    return " ".join(text.split())[:max_len]


def select_shallow_path_candidates(
    candidates: list[dict[str, Any]],
    *,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Prefer shallow relative paths (often user-curated); stable tie-break by ``rel_posix``."""
    if not candidates or limit <= 0:
        return []
    return sorted(
        candidates,
        key=lambda c: (len(str(c.get("rel_posix", ""))), str(c.get("rel_posix", ""))),
    )[:limit]


def select_rank_pool(
    candidates: list[dict[str, Any]],
    query: str,
    *,
    limit: int = 30,
) -> list[dict[str, Any]]:
    """Mix token-matching files (even deep paths) with shallow paths for LLM rerank."""
    if not candidates or limit <= 0:
        return []
    tokens = coarse_query_tokens(query)
    q_lower = (query or "").strip().lower()
    shallow = select_shallow_path_candidates(candidates, limit=limit)
    if not tokens and not q_lower:
        return shallow

    by_score = sorted(
        candidates,
        key=lambda c: (
            -_candidate_token_score(c, tokens, q_lower=q_lower),
            len(str(c.get("rel_posix", ""))),
            str(c.get("rel_posix", "")),
        ),
    )
    pool: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(c: dict[str, Any]) -> None:
        rel = str(c.get("rel_posix", ""))
        if rel in seen:
            return
        seen.add(rel)
        pool.append(c)

    for c in by_score:
        if _candidate_token_score(c, tokens, q_lower=q_lower) <= 0:
            break
        add(c)
        if len(pool) >= max(limit // 2, 12):
            break
    for c in shallow:
        add(c)
        if len(pool) >= limit:
            break
    if len(pool) < limit:
        for c in by_score:
            add(c)
            if len(pool) >= limit:
                break
    return pool[:limit]


async def attach_previews_to_candidates(
    candidates: list[dict[str, Any]],
    *,
    max_preview: int = 200,
    max_raw_bytes: int = 512,
    concurrency: int = 24,
) -> list[dict[str, Any]]:
    """Copy candidates and add ``preview`` (512-byte head, squashed to one line) via thread pool."""
    if not candidates:
        return []
    sem = asyncio.Semaphore(concurrency)
    loop = asyncio.get_running_loop()

    async def enrich(c: dict[str, Any]) -> dict[str, Any]:
        row = dict(c)
        async with sem:
            prev = await loop.run_in_executor(
                None,
                partial(read_file_preview_head, Path(c["abs_path"]), max_bytes=max_raw_bytes),
            )
        row["preview"] = _squash_preview(prev or "", max_len=max_preview)
        return row

    return list(await asyncio.gather(*[enrich(c) for c in candidates]))


async def _call_rerank_llm(
    provider: "LLMProvider",
    model: str | None,
    messages: list[dict[str, str]],
    *,
    timeout_s: float,
) -> tuple[str | None, str | None]:
    """Returns ``(raw_text, warning_code)``."""
    try:
        resp = await asyncio.wait_for(
            provider.chat_with_retry(
                messages,
                tools=None,
                model=model,
                max_tokens=1200,
                temperature=0.0,
                reasoning_effort="minimal",
                tool_choice=None,
            ),
            timeout=timeout_s,
        )
    except asyncio.TimeoutError:
        logger.warning("rerank_candidates_by_llm timed out")
        return None, "llm_timeout"
    except Exception as exc:
        logger.warning("rerank_candidates_by_llm call failed: {}", exc)
        return None, f"llm_error:{exc!s}"

    raw_text = assistant_text_for_parse(resp)
    if getattr(resp, "finish_reason", None) == "error" and not raw_text:
        return None, "llm_error_empty"
    if not raw_text:
        return None, "llm_error_empty"
    return raw_text, None


async def rerank_candidates_by_llm(
    provider: "LLMProvider",
    model: str | None,
    query: str,
    candidates: list[dict[str, Any]],
    *,
    top_k: int = 20,
    timeout_s: float = 75.0,
) -> dict[str, Any]:
    """Ask LLM to rank candidates; fall back to heuristic scoring if JSON parse fails."""
    if not candidates:
        return {"items": [], "warning": None}

    pool = select_rank_pool(candidates, query, limit=30)

    payload: list[dict[str, Any]] = []
    for i, c in enumerate(pool):
        ext = Path(c["name"]).suffix.lower().lstrip(".") or "file"
        payload.append(
            {
                "index": i,
                "path": c.get("rel_posix", ""),
                "type": ext,
                "preview": (c.get("preview") or "")[:200],
            }
        )

    user_block = (
        f"用户查询：{query}\n\n候选文件列表：\n"
        f"{json.dumps(payload, ensure_ascii=False, separators=(',', ':'))}\n\n"
        "请选出最相关的文件并排序，只返回 JSON 数组。"
    )
    messages = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {"role": "user", "content": user_block},
    ]

    raw_text, warn = await _call_rerank_llm(provider, model, messages, timeout_s=timeout_s)
    if warn:
        items = heuristic_rank_candidates(query, pool, top_k=top_k)
        if items:
            return {"items": items, "warning": warn}
        return {"items": [], "warning": warn}

    parsed = _parse_rerank_array(raw_text or "")
    if not parsed:
        retry_user = (
            "只输出 JSON 数组，格式示例："
            '[{"index":0,"relevance_score":8,"reason":"匹配"}]。不要 Markdown，不要解释。\n\n'
            + user_block
        )
        retry_messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": retry_user},
        ]
        raw2, warn2 = await _call_rerank_llm(
            provider, model, retry_messages, timeout_s=min(timeout_s, 45.0)
        )
        if warn2:
            items = heuristic_rank_candidates(query, pool, top_k=top_k)
            if items:
                return {"items": items, "warning": warn2}
            return {"items": [], "warning": warn2}
        parsed = _parse_rerank_array(raw2 or "")

    if not parsed:
        logger.warning(
            "rerank JSON parse failed, using heuristic (raw_len={})",
            len(raw_text or ""),
        )
        items = heuristic_rank_candidates(query, pool, top_k=top_k)
        if items:
            return {"items": items, "warning": None}
        return {"items": [], "warning": "json_parse_failed"}

    items = _items_from_parsed(parsed, pool, top_k=top_k)
    if not items:
        items = heuristic_rank_candidates(query, pool, top_k=top_k)
        if items:
            return {"items": items, "warning": None}
        return {"items": [], "warning": "no_valid_indices"}

    return {"items": items, "warning": None}


def stable_fallback_items(candidates: list[dict[str, Any]], *, top_k: int = 20) -> list[dict[str, Any]]:
    """When LLM fails: sort by mtime desc then path, return API-shaped rows without scores."""
    sorted_c = sorted(
        candidates,
        key=lambda c: (-int(c.get("mtime", 0)), str(c.get("rel_posix", ""))),
    )
    out: list[dict[str, Any]] = []
    for c in sorted_c[:top_k]:
        out.append(
            {
                "path": c["rel_posix"],
                "name": c["name"],
                "size": c["size"],
                "mtime": c["mtime"],
            }
        )
    return out
