"""ClawHub (clawhub.ai) 公开只读 API — 搜索与列表，无需密钥。"""

from __future__ import annotations

import json
import os
import re
from typing import Any
from urllib.parse import urlencode

from uniflo.market.installed_store import InstalledStore

DEFAULT_CLAWHUB_BASE = "https://clawhub.ai"


def clawhub_live_enabled() -> bool:
    v = (os.environ.get("UNIFLO_CLAWHUB_LIVE") or "").strip().lower()
    if v in ("0", "false", "no", "off"):
        return False
    return True


def resolve_clawhub_base_url() -> str:
    u = (os.environ.get("UNIFLO_CLAWHUB_BASE_URL") or "").strip().rstrip("/")
    return u or DEFAULT_CLAWHUB_BASE


def clawhub_slug_install_allowed(item_id: str) -> bool:
    """与 registry slug 对齐：小写字母、数字、连字符。"""
    s = item_id.strip().lower()
    if len(s) < 1 or len(s) > 220:
        return False
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9-]*", s))


def _rows_from_slugs(
    items: list[dict[str, Any]],
    installed: InstalledStore,
    *,
    limit: int,
) -> list[dict[str, Any]]:
    keys = installed.list_keys()
    out: list[dict[str, Any]] = []
    for it in items[:limit]:
        if not isinstance(it, dict):
            continue
        slug = str(it.get("slug") or "").strip().lower()
        if not slug:
            continue
        name = str(it.get("displayName") or slug).strip() or slug
        desc = str(it.get("summary") or "").strip()
        is_in = ("clawhub", slug) in keys
        base = resolve_clawhub_base_url().rstrip("/")
        stars_n: int | None = None
        stats = it.get("stats")
        if isinstance(stats, dict):
            s = stats.get("stars")
            if isinstance(s, (int, float)):
                stars_n = int(s)
        row: dict[str, Any] = {
            "id": f"clawhub:{slug}",
            "source": "clawhub",
            "name": name,
            "description": desc,
            "installed": is_in,
            "data_mode": "live",
            "item_id": slug,
            "skill_url": f"{base}/skills/{slug}",
        }
        if stars_n is not None:
            row["stars"] = stars_n
        out.append(row)
    return out


def _parse_json_body(text: str) -> dict[str, Any] | None:
    try:
        p = json.loads(text)
    except json.JSONDecodeError:
        return None
    return p if isinstance(p, dict) else None


def normalize_clawhub_browse_sort(value: str | None) -> str:
    """Clawhub GET /api/v1/skills 的 sort：updated | stars。"""
    s = (value or "").strip().lower()
    if s in ("stars", "star", "github"):
        return "stars"
    if s in ("recent", "updated", "update"):
        return "updated"
    return "updated"


async def fetch_clawhub_market_rows(
    user_q: str | None,
    installed: InstalledStore,
    *,
    limit: int = 48,
    cursor: str | None = None,
    browse_sort: str | None = None,
    search_mode: str = "keyword",
) -> tuple[list[dict[str, Any]] | None, str | None, list[str], dict[str, Any]]:
    """GET /api/v1/search（有 q）或 /api/v1/skills（浏览）；成功 (rows, None, warnings, meta)。"""
    import ssl

    import aiohttp

    lim = max(1, min(int(limit), 100))
    base = resolve_clawhub_base_url().rstrip("/")
    q_eff = (user_q or "").strip()
    warnings: list[str] = []
    mode_l = (search_mode or "keyword").strip().lower()
    if mode_l not in ("keyword", "ai"):
        mode_l = "keyword"
    sort_api = normalize_clawhub_browse_sort(browse_sort)
    meta_out: dict[str, Any] = {
        "has_more": False,
        "next_cursor": None,
        "limit": lim,
        "mode": "search" if q_eff else "browse",
        "sort": sort_api,
        "search_mode": mode_l,
    }

    if q_eff:
        path = f"/api/v1/search?{urlencode({'q': q_eff, 'limit': str(lim)})}"
        if mode_l == "ai":
            warnings.append("Clawhub：「AI 语义」与关键词共用官方 /api/v1/search 接口。")
    else:
        q_parts = [
            ("limit", str(lim)),
            ("sort", sort_api),
            ("nonSuspiciousOnly", "true"),
        ]
        if cursor and cursor.strip():
            q_parts.append(("cursor", cursor.strip()))
        path = f"/api/v1/skills?{urlencode(q_parts)}"
        if mode_l == "ai":
            warnings.append("Clawhub：浏览列表无独立 AI 接口；「AI 语义」下仍按关键词浏览 /api/v1/skills。")

    url = f"{base}{path}"
    headers = {"Accept": "application/json"}

    ssl_ctx: ssl.SSLContext | None = None
    try:
        import certifi

        ssl_ctx = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        ssl_ctx = None

    connector = aiohttp.TCPConnector(ssl=ssl_ctx) if ssl_ctx is not None else None
    timeout = aiohttp.ClientTimeout(total=28, sock_read=22)

    try:
        async with aiohttp.ClientSession(
            timeout=timeout,
            trust_env=True,
            connector=connector,
        ) as session:
            async with session.get(url, headers=headers) as resp:
                text = await resp.text()
                status = resp.status

            if status == 429:
                return None, "ClawHub API 限流（429），请稍后重试", warnings, meta_out

            payload = _parse_json_body(text)
            if payload is None:
                if status != 200:
                    return None, f"ClawHub HTTP {status}（非 JSON）", warnings, meta_out
                return None, "ClawHub 返回非 JSON", warnings, meta_out

            items: list[dict[str, Any]] = []
            if q_eff:
                raw = payload.get("results")
                if isinstance(raw, list):
                    items = [x for x in raw if isinstance(x, dict)]
                rows = _rows_from_slugs(items, installed, limit=lim)
                if not rows and q_eff:
                    warnings.append("ClawHub 搜索无结果；可换关键词或清空搜索浏览最新技能。")
                nc = payload.get("nextCursor")
                if isinstance(nc, str) and nc.strip():
                    meta_out["next_cursor"] = nc.strip()
                    meta_out["has_more"] = True
                return rows, None, warnings, meta_out

            raw = payload.get("items")
            if isinstance(raw, list):
                items = [x for x in raw if isinstance(x, dict)]
            rows = _rows_from_slugs(items, installed, limit=lim)
            nc = payload.get("nextCursor")
            if isinstance(nc, str) and nc.strip():
                meta_out["next_cursor"] = nc.strip()
                meta_out["has_more"] = True
            return rows, None, warnings, meta_out
    except Exception as exc:  # noqa: BLE001
        return None, f"ClawHub 网络错误: {exc}", warnings, meta_out
