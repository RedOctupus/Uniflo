"""Async SearXNG JSON search via aiohttp only."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import aiohttp
from aiohttp import ClientTimeout

from clean_content import truncate_snippet


async def web_search(
    query: str,
    session: aiohttp.ClientSession,
    *,
    endpoint: str,
    timeout_s: float,
    max_results: int,
) -> list[dict[str, str]]:
    """
    GET endpoint?q=...&format=json — returns title/url/content dicts.
    No HTML page fetch; empty list on timeout or error.
    """
    if not query.strip():
        return []
    to = ClientTimeout(total=max(0.5, timeout_s), connect=min(3.0, timeout_s))
    try:
        async with session.get(
            endpoint,
            params={"q": query.strip(), "format": "json"},
            timeout=to,
            allow_redirects=True,
            headers={"Accept": "application/json"},
        ) as resp:
            if resp.status != 200:
                return []
            text = await resp.text()
    except (asyncio.TimeoutError, aiohttp.ClientError, OSError):
        return []

    try:
        data: dict[str, Any] = json.loads(text)
    except json.JSONDecodeError:
        return []

    raw_results = data.get("results")
    if not isinstance(raw_results, list):
        return []

    out: list[dict[str, str]] = []
    for item in raw_results[:max_results]:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        link = str(item.get("url") or "").strip()
        body = str(item.get("content") or item.get("snippet") or "").strip()
        body = truncate_snippet(body)
        if title or link or body:
            out.append({"title": title, "url": link, "content": body})
    return out


async def web_search_wait(
    query: str,
    session: aiohttp.ClientSession,
    *,
    endpoint: str,
    timeout_s: float,
    max_results: int,
) -> list[dict[str, str]]:
    """Same as web_search but wrapped in asyncio.wait_for for hard cap."""
    try:
        return await asyncio.wait_for(
            web_search(
                query,
                session,
                endpoint=endpoint,
                timeout_s=timeout_s,
                max_results=max_results,
            ),
            timeout=timeout_s + 0.5,
        )
    except asyncio.TimeoutError:
        return []
