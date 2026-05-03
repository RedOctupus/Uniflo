"""Inject SearXNG snippets into chat completions + strip debug prefixes from JSON responses."""

from __future__ import annotations

import json
import re
from typing import Any

import aiohttp

from cache import TtlCache, sha256_hex
from clean_content import clean_search_content
from config import Settings
from intent import need_web_search
from searx_client import web_search_wait

REF_MARKER = "【联网实时参考资料】"
_MSG_TIME_RE = re.compile(r"\[Message Time:[^\]]+\]\s*")


def _results_cache_key(query: str) -> str:
    n = " ".join(query.strip().lower().split())
    return sha256_hex([n.encode("utf-8")])


def _last_user_string_content(messages: Any) -> str | None:
    if not isinstance(messages, list):
        return None
    for m in reversed(messages):
        if not isinstance(m, dict) or m.get("role") != "user":
            continue
        c = m.get("content")
        if isinstance(c, str) and c.strip():
            return c
    return None


def _messages_have_reference(messages: Any) -> bool:
    if not isinstance(messages, list):
        return False
    for m in messages:
        if not isinstance(m, dict):
            continue
        c = m.get("content")
        if isinstance(c, str) and REF_MARKER in c:
            return True
    return False


def _inject_system_before_last_user(messages: list[Any], ref_text: str) -> list[Any]:
    sys_msg: dict[str, str] = {
        "role": "system",
        "content": (
            f"{REF_MARKER}\n"
            "以下是检索摘要（仅供事实核对；请结合用户最后一轮问题作答，同一轮内尽量直接交付表格或文件说明）：\n\n"
            f"{ref_text}"
        ),
    }
    idx: int | None = None
    for i in range(len(messages) - 1, -1, -1):
        if isinstance(messages[i], dict) and messages[i].get("role") == "user":
            idx = i
            break
    if idx is None:
        return messages
    return messages[:idx] + [sys_msg] + messages[idx:]


def format_results_for_prompt(items: list[dict[str, str]]) -> str:
    lines: list[str] = []
    for i, it in enumerate(items, 1):
        title = it.get("title", "")
        url = it.get("url", "")
        body = it.get("content", "")
        lines.append(f"{i}. {title}\n   {url}\n   {body}")
    return clean_search_content("\n\n".join(lines))


async def maybe_enrich_chat_body(
    body: dict[str, Any],
    http: aiohttp.ClientSession,
    settings: Settings,
    result_cache: TtlCache | None,
) -> tuple[dict[str, Any], bool]:
    """
    If rules say web search and client allows it, insert a system message with SearXNG snippets.
    Returns (possibly mutated body, True if injected).
    """
    if not settings.enable_websearch_injection:
        return body, False

    enable = body.get("enable_web_search")
    if enable is False:
        return body, False

    messages = body.get("messages")
    if not isinstance(messages, list) or not messages:
        return body, False

    if _messages_have_reference(messages):
        return body, False

    last_user = _last_user_string_content(messages)
    if not last_user or not need_web_search(last_user):
        return body, False

    results: list[dict[str, str]] = []
    cache_key = _results_cache_key(last_user)
    if result_cache is not None:
        raw = result_cache.get(cache_key)
        if raw:
            try:
                parsed = json.loads(raw.decode("utf-8"))
                if isinstance(parsed, list):
                    results = [x for x in parsed if isinstance(x, dict)]
            except (UnicodeDecodeError, json.JSONDecodeError, TypeError):
                results = []

    if not results:
        results = await web_search_wait(
            last_user,
            http,
            endpoint=settings.searxng_api_url,
            timeout_s=settings.search_timeout_s,
            max_results=settings.search_result_num,
        )
        if result_cache is not None and results:
            try:
                payload = json.dumps(results, ensure_ascii=False).encode("utf-8")
                result_cache.set(cache_key, payload)
            except Exception:
                pass

    if results:
        ref_text = format_results_for_prompt(results)
    else:
        ref_text = clean_search_content(
            "（实时搜索未返回结果或服务暂时不可用；请根据常识作答并提示用户自行核实时效信息。）",
        )

    body["messages"] = _inject_system_before_last_user(list(messages), ref_text)
    return body, True


def strip_message_time_in_completion_payload(obj: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Remove [Message Time: …] from assistant message content. Returns (obj, changed)."""
    changed = False
    choices = obj.get("choices")
    if not isinstance(choices, list):
        return obj, False
    for ch in choices:
        if not isinstance(ch, dict):
            continue
        msg = ch.get("message")
        if isinstance(msg, dict):
            c = msg.get("content")
            if isinstance(c, str) and _MSG_TIME_RE.search(c):
                msg["content"] = _MSG_TIME_RE.sub("", c)
                changed = True
    return obj, changed
