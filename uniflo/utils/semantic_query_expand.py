"""LLM-based keyword expansion for workspace semantic coarse filter (path/filename OR match)."""

from __future__ import annotations

import asyncio
import json
import re
from typing import TYPE_CHECKING, Any

from loguru import logger

from uniflo.utils.llm_response_text import assistant_text_for_parse, extract_json_array_blob

if TYPE_CHECKING:
    from uniflo.providers.base import LLMProvider

try:
    import json_repair
except ImportError:  # pragma: no cover
    json_repair = None  # type: ignore[misc, assignment]

__all__ = ("expand_workspace_search_coarse_query",)

_SYSTEM = """你是「本地文件路径 / 文件名」检索用的关键词发散助手。

用户会输入一句自然语言或概念（例如「数据库」「做笔记的软件」「前端的打包工具」），往往与磁盘上的**英文文件名、目录名、缩写**不一致。你要输出若干**更可能出现在真实路径与文件名里的子串**（中英文均可），供程序做 OR 子串匹配以扩大召回。

硬性规则：
- 只输出一个 **JSON 字符串数组**（例如 ["mysql","postgres","sql"]），不要 Markdown、不要解释、不要键值对象。
- 数组长度 **5～12**；每个字符串长度 **2～32** 字符。
- 优先：产品名、协议名、缩写、常见拼写、同领域技术词（与用户意图强相关）。
- **禁止**单独输出极易滥召回的泛词（勿作为数组元素）：data, file, code, test, temp, tmp, log, doc, work, home, user, app, src, lib, bin, dev, api, web, org, com, net, pdf, txt, md（扩展名单独无意义）。
- 不要输出完整句子或空格过多的短语；不要重复用户原话超过两次。
- 若用户输入已是英文技术名，补充常见变体（如大小写、简写）。"""

_BANNED_TERM_LOWER: frozenset[str] = frozenset(
    {
        "data",
        "file",
        "code",
        "test",
        "temp",
        "tmp",
        "log",
        "doc",
        "work",
        "home",
        "user",
        "app",
        "src",
        "lib",
        "bin",
        "dev",
        "api",
        "web",
        "org",
        "com",
        "net",
        "pdf",
        "txt",
        "md",
        "the",
        "and",
    }
)


def _strip_json_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(?:json)?\s*", "", t, flags=re.IGNORECASE)
        if "```" in t:
            t = t.split("```", 1)[0]
    return t.strip()


def _parse_string_array(raw: str) -> list[str] | None:
    text = extract_json_array_blob(_strip_json_fences(raw))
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
    out: list[str] = []
    for item in data:
        if isinstance(item, str):
            s = item.strip()
            if 2 <= len(s) <= 32:
                out.append(s)
        elif item is not None:
            s = str(item).strip()
            if 2 <= len(s) <= 32:
                out.append(s)
    return out or None


def _sanitize_terms(terms: list[str], *, max_terms: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for t in terms:
        s = t.strip()
        if not s:
            continue
        tl = s.lower()
        if len(tl) < 2 or len(tl) > 32:
            continue
        if tl in _BANNED_TERM_LOWER:
            continue
        if any(c.isspace() for c in s):
            continue
        if not re.fullmatch(r"(?u)[\w.+\-\u4e00-\u9fff]+", s):
            continue
        if tl in seen:
            continue
        seen.add(tl)
        out.append(s)
        if len(out) >= max_terms:
            break
    return out


def build_wide_coarse_query(user_query: str, expansion: list[str], *, max_tokens: int = 20) -> str:
    """Merge user query tokens with *expansion* for :func:`collect_candidates` OR-token matching."""
    base = (user_query or "").strip()
    if not base and not expansion:
        return ""
    seen: set[str] = set()
    parts_out: list[str] = []

    def push_token(tok: str) -> None:
        tl = tok.strip().lower()
        if len(tl) < 2 or len(tl) > 32:
            return
        if tl in _BANNED_TERM_LOWER:
            return
        if tl in seen:
            return
        seen.add(tl)
        parts_out.append(tok.strip())

    for chunk in base.replace(",", " ").split():
        push_token(chunk)
        if len(parts_out) >= max_tokens:
            return " ".join(parts_out)
    for ex in expansion:
        for chunk in ex.replace(",", " ").split():
            push_token(chunk)
            if len(parts_out) >= max_tokens:
                return " ".join(parts_out)
    return " ".join(parts_out) if parts_out else base


async def expand_workspace_search_coarse_query(
    provider: "LLMProvider",
    model: str | None,
    user_query: str,
    *,
    timeout_s: float = 30.0,
    max_expansion_terms: int = 12,
) -> tuple[str, list[str], str | None]:
    """Return ``(wide_query, expansion_terms_only, warning)`` for coarse collection.

    On any failure, returns ``(user_query.strip(), [], "expand_skipped")`` or similar short warning.
    """
    q = (user_query or "").strip()
    if not q:
        return "", [], None

    messages = [
        {"role": "system", "content": _SYSTEM},
        {
            "role": "user",
            "content": f"用户检索意图：{q}\n\n请只输出 JSON 字符串数组。",
        },
    ]
    try:
        resp = await asyncio.wait_for(
            provider.chat_with_retry(
                messages,
                tools=None,
                model=model,
                max_tokens=500,
                temperature=0.1,
                reasoning_effort="minimal",
                tool_choice=None,
            ),
            timeout=timeout_s,
        )
    except asyncio.TimeoutError:
        logger.warning("expand_workspace_search_coarse_query timed out")
        return q, [], "expand_timeout"
    except Exception as exc:
        logger.warning("expand_workspace_search_coarse_query failed: {}", exc)
        return q, [], "expand_error"

    raw_text = assistant_text_for_parse(resp)
    if getattr(resp, "finish_reason", None) == "error" and not raw_text:
        return q, [], "expand_empty"
    if not raw_text:
        logger.warning(
            "expand_workspace_search_coarse_query empty body finish_reason={}",
            getattr(resp, "finish_reason", None),
        )
        return q, [], "expand_empty"

    parsed = _parse_string_array(raw_text)
    if not parsed:
        return q, [], "expand_parse_failed"

    cleaned = _sanitize_terms(parsed, max_terms=max_expansion_terms)
    if not cleaned:
        return q, [], "expand_filtered_empty"

    wide = build_wide_coarse_query(q, cleaned, max_tokens=20)
    if not wide.strip():
        wide = q
    return wide, cleaned, None
