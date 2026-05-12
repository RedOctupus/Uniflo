"""LLM-based reranking of workspace search candidates using file path + text previews."""

from __future__ import annotations

import asyncio
import json
import re
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from loguru import logger

from uniflo.utils.workspace_search_candidates import read_file_preview_head

if TYPE_CHECKING:
    from uniflo.providers.base import LLMProvider

try:
    import json_repair
except ImportError:  # pragma: no cover
    json_repair = None  # type: ignore[misc, assignment]

__all__ = (
    "attach_previews_to_candidates",
    "rerank_candidates_by_llm",
    "select_shallow_path_candidates",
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

按 relevance_score 从高到低排序输出数组。只返回 JSON 数组，不要其他文字、不要 Markdown 围栏。"""


def _strip_json_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
        if "```" in t:
            t = t.split("```", 1)[0]
    return t.strip()


def _parse_rerank_array(raw: str) -> list[dict[str, Any]] | None:
    text = _strip_json_fences(raw)
    if not text:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        if json_repair is None:
            return None
        try:
            data = json_repair.loads(text)
        except Exception:
            return None
    if not isinstance(data, list):
        return None
    out: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        try:
            idx = int(item.get("index", -1))
        except (TypeError, ValueError):
            continue
        try:
            score = int(item.get("relevance_score", 0))
        except (TypeError, ValueError):
            score = 0
        score = max(1, min(10, score))
        reason = str(item.get("reason", "")).strip()[:80]
        out.append({"index": idx, "relevance_score": score, "reason": reason})
    return out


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


async def rerank_candidates_by_llm(
    provider: "LLMProvider",
    model: str | None,
    query: str,
    candidates: list[dict[str, Any]],
    *,
    top_k: int = 20,
    timeout_s: float = 75.0,
) -> dict[str, Any]:
    """Ask LLM to rank candidates; return ``items`` (API-shaped rows) and optional ``warning``."""
    if not candidates:
        return {"items": [], "warning": None}

    pool = select_shallow_path_candidates(candidates, limit=30)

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

    try:
        resp = await asyncio.wait_for(
            provider.chat_with_retry(
                messages,
                tools=None,
                model=model,
                max_tokens=800,
                temperature=0.0,
                tool_choice=None,
            ),
            timeout=timeout_s,
        )
    except asyncio.TimeoutError:
        logger.warning("rerank_candidates_by_llm timed out")
        return {"items": [], "warning": "llm_timeout"}
    except Exception as exc:
        logger.warning("rerank_candidates_by_llm call failed: {}", exc)
        return {"items": [], "warning": f"llm_error:{exc!s}"}

    if getattr(resp, "finish_reason", None) == "error" or not (resp.content or "").strip():
        return {"items": [], "warning": "llm_error_empty"}

    parsed = _parse_rerank_array(resp.content or "")
    if not parsed:
        return {"items": [], "warning": "json_parse_failed"}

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

    if not items:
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
