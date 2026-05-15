"""SkillsMP (SkillMp) HTTP API — 关键词 / AI 检索；密钥仅来自环境变量。"""

from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import urlencode

from uniflo.market.installed_store import InstalledStore

DEFAULT_SKILLMP_BASE = "https://skillsmp.com"
DEFAULT_BROWSE_Q = "skills"


def resolve_skillmp_api_key() -> str | None:
    k = (os.environ.get("UNIFLO_SKILLMP_API_KEY") or os.environ.get("SKILLMP_API_KEY") or "").strip()
    return k or None


def resolve_skillmp_base_url() -> str:
    u = (os.environ.get("UNIFLO_SKILLMP_BASE_URL") or "").strip().rstrip("/")
    return u or DEFAULT_SKILLMP_BASE


def effective_skillmp_query(user_q: str | None) -> str:
    t = (user_q or "").strip()
    return t if t else DEFAULT_BROWSE_Q


def normalize_skillmp_keyword_sort(value: str | None) -> str:
    """SkillsMP GET /api/v1/skills/search 的 sortBy：stars | recent（见官方文档）。"""
    s = (value or "").strip().lower()
    if s == "recent":
        return "recent"
    if s == "stars":
        return "stars"
    # 与历史默认一致（此前硬编码 sortBy=stars）
    return "stars"


def _coerce_skill_dict(obj: Any) -> dict[str, Any] | None:
    """将列表元素或嵌套对象规范为 SkillsMP skill 字典（含 id / name / description 等）。"""
    if not isinstance(obj, dict):
        return None
    inner = obj.get("skill")
    if isinstance(inner, dict) and (inner.get("id") or inner.get("name")):
        return inner
    if obj.get("id") and (obj.get("name") is not None or obj.get("description") is not None):
        return obj
    return None


def _skills_from_mixed_list(block: list[Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in block:
        sk = _coerce_skill_dict(item)
        if sk:
            out.append(sk)
    return out


def _extract_skills(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """解析 SkillsMP JSON：`/skills/search` 多为 `data.skills`；`/skills/ai-search` 常见 `data.data[].skill`。"""
    data = payload.get("data")
    if isinstance(data, dict):
        skills = data.get("skills")
        if isinstance(skills, list) and skills:
            return [x for x in skills if isinstance(x, dict)]
        for key in ("data", "results", "items", "matches"):
            block = data.get(key)
            if isinstance(block, list) and block:
                got = _skills_from_mixed_list(block)
                if got:
                    return got
    if isinstance(data, list) and data:
        return _skills_from_mixed_list(data)
    return []


def rank_market_rows_by_query_intent(rows: list[dict[str, Any]], user_q: str | None) -> list[dict[str, Any]]:
    """在已有 API 排序基础上，按用户查询做轻量相关性加权（中英混合，无额外网络请求）。"""
    raw = (user_q or "").strip()
    if not raw or len(rows) <= 1:
        return rows
    q_lower = raw.lower()
    ascii_tokens = [m.group(0) for m in re.finditer(r"[a-z0-9]{2,}", q_lower)]
    cjk_chars = [c for c in raw if "\u4e00" <= c <= "\u9fff"]
    cjk_bigrams: list[str] = []
    s = "".join(cjk_chars)
    if len(s) >= 2:
        for i in range(len(s) - 1):
            cjk_bigrams.append(s[i : i + 2])

    def score_row(r: dict[str, Any]) -> float:
        name = str(r.get("name") or "")
        desc = str(r.get("description") or "")
        blob_l = f"{name} {desc}".lower()
        blob_raw = f"{name}{desc}"
        sc = 0.0
        if q_lower and q_lower in blob_l:
            sc += 14.0
        elif raw in blob_raw:
            sc += 14.0
        for t in ascii_tokens:
            if t in blob_l:
                sc += 4.0 + min(len(t), 12) * 0.05
        for bg in cjk_bigrams:
            if bg in blob_raw:
                sc += 3.0
        for c in cjk_chars:
            if c in blob_raw:
                sc += 0.35
        return sc

    indexed = list(enumerate(rows))
    indexed.sort(key=lambda ix: (-score_row(ix[1]), ix[0]))
    return [r for _, r in indexed]


def skillsmp_response_to_market_rows(
    skills: list[dict[str, Any]],
    installed: InstalledStore,
) -> list[dict[str, Any]]:
    keys = installed.list_keys()
    out: list[dict[str, Any]] = []
    for sk in skills:
        sid = str(sk.get("id") or "").strip()
        if not sid:
            continue
        name = str(sk.get("name") or sid)
        desc = str(sk.get("description") or "")
        author = sk.get("author")
        if author:
            desc = f"{desc}\n作者: {author}".strip() if desc else f"作者: {author}"
        is_in = ("skillmp", sid) in keys
        out.append(
            {
                "id": f"skillmp:{sid}",
                "source": "skillmp",
                "name": name,
                "description": desc,
                "installed": is_in,
                "data_mode": "live",
                "item_id": sid,
                "skill_url": sk.get("skillUrl") if isinstance(sk.get("skillUrl"), str) else None,
                "stars": sk.get("stars") if isinstance(sk.get("stars"), (int, float)) else None,
            }
        )
    return out


def skillmp_item_id_allowed_live(item_id: str) -> bool:
    if len(item_id) < 2 or len(item_id) > 400:
        return False
    for ch in item_id:
        if ch.isalnum() or ch in "._-":
            continue
        return False
    return True


def _skillmp_meta_from_payload(
    payload: dict[str, Any] | None,
    *,
    mode_eff: str,
    page_n: int,
    lim: int,
    skills_count: int,
) -> dict[str, Any]:
    """从 SkillsMP 响应推断关键词分页：根级或 data 的 total（官方文档常见）、pagination、满页启发式。"""
    out: dict[str, Any] = {
        "page": page_n,
        "limit": lim,
        "has_more": False,
        "mode": mode_eff,
    }
    if mode_eff != "keyword":
        return out
    if page_n >= 100_000:
        return out

    total_match: int | None = None
    if payload:
        rt = payload.get("total")
        if isinstance(rt, (int, float)):
            total_match = int(rt)
        d0 = payload.get("data")
        if isinstance(d0, dict) and total_match is None:
            for key in ("total", "totalCount"):
                x = d0.get(key)
                if isinstance(x, (int, float)):
                    total_match = int(x)
                    break

    pg: dict[str, Any] | None = None
    if payload and isinstance(payload.get("data"), dict):
        pgr = payload["data"].get("pagination")
        if isinstance(pgr, dict):
            pg = pgr

    if isinstance(pg, dict):
        try:
            out["page"] = int(pg.get("page", page_n))
        except (TypeError, ValueError):
            out["page"] = page_n
        for key_py, key_api in (
            ("total", "total"),
            ("total_pages", "totalPages"),
        ):
            v = pg.get(key_api)
            if isinstance(v, (int, float)):
                out[key_py] = int(v)
        te = pg.get("totalIsExact")
        if isinstance(te, bool):
            out["total_is_exact"] = te
        pt = pg.get("total")
        if isinstance(pt, (int, float)):
            total_match = int(pt)

    if total_match is not None and lim > 0:
        out["total"] = total_match
        if "total_pages" not in out:
            out["total_pages"] = max(1, (total_match + lim - 1) // lim)
        out["has_more"] = page_n * lim < total_match
        return out

    if isinstance(pg, dict):
        hn = pg.get("hasNext")
        if hn is None:
            hn = pg.get("has_next")
        if isinstance(hn, bool):
            out["has_more"] = hn
        else:
            tp = pg.get("totalPages")
            cp = pg.get("page")
            if isinstance(tp, (int, float)) and isinstance(cp, (int, float)):
                out["has_more"] = int(cp) < int(tp)
            else:
                out["has_more"] = skills_count >= lim
        # 部分响应里 hasNext 恒为 false；若本页满页则仍允许尝试下一页（末页多为 skills_count < lim）
        if hn is False and not out["has_more"] and skills_count >= lim:
            out["has_more"] = True
        return out

    out["has_more"] = skills_count >= lim
    return out


async def fetch_skillmp_market_rows(
    api_key: str,
    user_q: str | None,
    *,
    mode: str,
    installed: InstalledStore,
    limit: int = 40,
    keyword_sort_by: str | None = None,
    page: int = 1,
) -> tuple[list[dict[str, Any]] | None, str | None, list[str], dict[str, Any]]:
    """调用 SkillsMP；成功返回 (rows, None, info_warnings, meta)；失败返回 (None, message, [], {})。"""
    import json
    import ssl

    import aiohttp

    base = resolve_skillmp_base_url()
    q_eff = effective_skillmp_query(user_q)
    mode_l = (mode or "keyword").strip().lower()
    if mode_l not in ("keyword", "ai"):
        mode_l = "keyword"

    lim = max(1, min(int(limit), 100))
    page_n = max(1, min(int(page), 100_000))

    if mode_l == "ai":
        path = "/api/v1/skills/ai-search"
        qs = urlencode({"q": q_eff})
    else:
        path = "/api/v1/skills/search"
        sort_by = normalize_skillmp_keyword_sort(keyword_sort_by)
        qs = urlencode({"q": q_eff, "page": page_n, "limit": lim, "sortBy": sort_by})

    url = f"{base}{path}?{qs}"
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    timeout = aiohttp.ClientTimeout(total=45, sock_read=38) if mode_l == "ai" else aiohttp.ClientTimeout(total=25, sock_read=20)

    ssl_ctx: ssl.SSLContext | None = None
    try:
        import certifi

        ssl_ctx = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        ssl_ctx = None

    connector = aiohttp.TCPConnector(ssl=ssl_ctx) if ssl_ctx is not None else None
    info_warnings: list[str] = []

    def _parse_payload(text_body: str) -> dict[str, Any] | None:
        try:
            p = json.loads(text_body)
        except Exception:
            return None
        return p if isinstance(p, dict) else None

    try:
        async with aiohttp.ClientSession(
            timeout=timeout,
            trust_env=True,
            connector=connector,
        ) as session:
            async with session.get(url, headers=headers) as resp:
                text = await resp.text()
                http_status = resp.status

            payload = _parse_payload(text)
            if payload is None:
                return None, "SkillsMP 返回非 JSON", [], {}

            if http_status != 200:
                if not payload.get("success"):
                    err = payload.get("error")
                    if isinstance(err, dict):
                        return (
                            None,
                            f"SkillsMP HTTP {http_status}: {err.get('code', '')} {err.get('message', '')}".strip(),
                            [],
                            {},
                        )
                return None, f"SkillsMP HTTP {http_status}", [], {}

            if not payload.get("success"):
                err = payload.get("error")
                if isinstance(err, dict):
                    code = err.get("code", "")
                    msg = err.get("message", "")
                    return None, f"SkillsMP: {code or 'error'} {msg}".strip(), [], {}
                return None, "SkillsMP 请求失败", [], {}

            skills = _extract_skills(payload)
            meta_payload: dict[str, Any] | None = payload

            if mode_l == "ai" and not skills:
                info_warnings.append(
                    "SkillsMP AI 语义未解析到条目或接口返回空列表；已回退为关键词搜索（GET /api/v1/skills/search）。"
                )
                sort_by = normalize_skillmp_keyword_sort(keyword_sort_by)
                kw_qs = urlencode({"q": q_eff, "page": page_n, "limit": lim, "sortBy": sort_by})
                kw_url = f"{base}/api/v1/skills/search?{kw_qs}"
                async with session.get(kw_url, headers=headers) as resp2:
                    text2 = await resp2.text()
                    http2 = resp2.status
                payload2 = _parse_payload(text2)
                if payload2 is None or http2 != 200 or not payload2.get("success"):
                    if payload2 and not payload2.get("success") and isinstance(payload2.get("error"), dict):
                        e2 = payload2["error"]
                        info_warnings.append(
                            f"关键词回退失败：{e2.get('code', '')} {e2.get('message', '')}".strip()
                        )
                    else:
                        info_warnings.append(f"关键词回退失败（HTTP {http2}）。")
                    meta_fb = _skillmp_meta_from_payload(
                        None,
                        mode_eff="keyword",
                        page_n=page_n,
                        lim=lim,
                        skills_count=0,
                    )
                    return skillsmp_response_to_market_rows([], installed), None, info_warnings, meta_fb
                skills = _extract_skills(payload2)
                mode_eff = "keyword"
                meta_payload = payload2
            else:
                mode_eff = mode_l

            rows = skillsmp_response_to_market_rows(skills, installed)
            if mode_l == "ai" and rows:
                rows = rank_market_rows_by_query_intent(rows, user_q)
            meta_out = _skillmp_meta_from_payload(
                meta_payload,
                mode_eff=mode_eff,
                page_n=page_n if mode_eff == "keyword" else 1,
                lim=lim,
                skills_count=len(skills),
            )
            return rows, None, info_warnings, meta_out
    except Exception as exc:  # noqa: BLE001 — 对外统一为可展示提示
        return None, f"SkillsMP 网络错误: {exc}", [], {}
