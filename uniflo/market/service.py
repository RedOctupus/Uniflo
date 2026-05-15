"""市场列表聚合与安装操作（边界见 docs/MARKET.md）。"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal

from uniflo.assets.store import AssetStore
from uniflo.catalog.builder import build_catalog
from uniflo.market.installed_store import InstalledStore
from uniflo.market.clawhub_client import clawhub_live_enabled, clawhub_slug_install_allowed
from uniflo.market.mock_items import MOCK_BY_SOURCE, mock_rows_for_source
from uniflo.market.user_items import user_item_exists
from uniflo.market.skillmp_client import (
    resolve_skillmp_api_key,
    skillmp_item_id_allowed_live,
)

MarketSource = Literal["uniflo", "clawhub", "skillmp"]
ALLOWED_SOURCES: frozenset[str] = frozenset({"uniflo", "clawhub", "skillmp"})
MOCK_INSTALL_SOURCES: frozenset[str] = frozenset({"clawhub", "skillmp"})


def get_market_meta() -> dict[str, Any]:
    from uniflo.config.env_bootstrap import load_uniflo_dotenv

    load_uniflo_dotenv()
    raw_skill = (os.environ.get("UNIFLO_SKILLMP_API_KEY") or os.environ.get("SKILLMP_API_KEY") or "").strip()
    skill_live = bool(raw_skill)
    return {
        "sources": {
            "uniflo": {
                "data_mode": "live",
                "note": "由本工作区 build_catalog 实时聚合，与 GET /api/catalog/items 同源逻辑。",
            },
            "clawhub": {
                "data_mode": "live" if clawhub_live_enabled() else "mock",
                "note": (
                    (
                        "默认实时拉取 https://clawhub.ai 公开 API（/api/v1/search 与 /api/v1/skills）；"
                        "与 GET /api/market/items 的 q 同步检索。设置 UNIFLO_CLAWHUB_LIVE=0 可关闭并回退 mock。"
                    )
                    if clawhub_live_enabled()
                    else (
                        "已关闭实时 ClawHub（UNIFLO_CLAWHUB_LIVE=0）：使用仓库内 mock 列表；"
                        "自定义条目见 market/user_market_items.json。"
                    )
                ),
                "future": "可接 ClawHub Bearer 写入能力等。",
                "user_items_path": "market/user_market_items.json",
                "api": "https://clawhub.ai/api/v1/search | /api/v1/skills",
                "live_enabled": clawhub_live_enabled(),
            },
            "skillmp": {
                "data_mode": "live" if skill_live else "mock",
                "note": (
                    "已配置 UNIFLO_SKILLMP_API_KEY 时走 SkillsMP REST（skillsmp.com，只读）；"
                    "否则使用仓库内静态 mock；自定义条目同 clawhub 写入 user_market_items.json。"
                ),
                "api": "https://skillsmp.com/api/v1/skills/search | /api/v1/skills/ai-search",
                "env_configured": skill_live,
                "user_items_path": "market/user_market_items.json",
            },
        },
        "installed_store_path": "market/installed.json",
        "skillmp_env_configured": skill_live,
        "clawhub_live_enabled": clawhub_live_enabled(),
    }


def _norm_q(q: str | None) -> str:
    return (q or "").strip().lower()


def _matches_q(name: str, description: str, qn: str) -> bool:
    if not qn:
        return True
    return qn in name.lower() or qn in description.lower()


def _uniflo_rows(
    workspace: Path,
    asset_store: AssetStore,
    runtime_config: Any,
    qn: str,
) -> list[dict[str, Any]]:
    rows = build_catalog(workspace=workspace, asset_store=asset_store, runtime_config=runtime_config, limit=2000)
    out: list[dict[str, Any]] = []
    for item in rows:
        if not isinstance(item, dict):
            continue
        cid = str(item.get("id") or "")
        title = str(item.get("title") or cid or "未命名")
        desc = str(item.get("description") or "")
        if not _matches_q(title, desc, qn):
            continue
        mid = f"uniflo:{cid}" if cid else "uniflo:unknown"
        row: dict[str, Any] = {
            "id": mid,
            "source": "uniflo",
            "name": title,
            "description": desc,
            "installed": True,
            "data_mode": "live",
            "catalog_id": cid or None,
            "kind": item.get("kind"),
        }
        if item.get("kind") == "second_level_run_skill" and cid.startswith("sls:"):
            sid = cid.split(":", 1)[1].strip()
            if sid.startswith("sls_"):
                row["editable"] = True
                row["second_level_skill_id"] = sid
        out.append(row)
    return out


def _user_market_rows(
    source: Literal["clawhub", "skillmp"],
    workspace: Path,
    installed: InstalledStore,
    qn: str,
) -> list[dict[str, Any]]:
    from uniflo.market.user_items import list_user_items

    out: list[dict[str, Any]] = []
    for row in list_user_items(workspace, source):
        iid = row["item_id"]
        name = row["name"]
        desc = row["description"]
        if not _matches_q(name, desc, qn):
            continue
        is_in = (source, iid) in installed.list_keys()
        out.append(
            {
                "id": f"{source}:{iid}",
                "source": source,
                "name": name,
                "description": desc,
                "installed": is_in,
                "data_mode": "local",
                "item_id": iid,
                "editable": True,
            }
        )
    return out


def _merge_market_by_item_id(base: list[dict[str, Any]], user: list[dict[str, Any]]) -> list[dict[str, Any]]:
    user_by_id = {str(u["item_id"]): u for u in user if u.get("item_id")}
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in base:
        iid = str(r.get("item_id") or "")
        if iid in user_by_id:
            out.append(user_by_id[iid])
            seen.add(iid)
        else:
            out.append(r)
    for iid, u in user_by_id.items():
        if iid not in seen:
            out.append(u)
    return out


def _mock_source_rows(source: MarketSource, installed: InstalledStore, qn: str) -> list[dict[str, Any]]:
    """Mock 行：有关键词时做子串过滤；若无命中则展示全部 mock（避免英文搜 skill 时 mock 全被滤掉）。"""
    keys = installed.list_keys()
    base = mock_rows_for_source(source)

    def _build(filter_q: bool) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for row in base:
            iid = str(row["item_id"])
            name = str(row["name"])
            desc = str(row["description"])
            if filter_q and qn and not _matches_q(name, desc, qn):
                continue
            is_in = (source, iid) in keys
            rows.append(
                {
                    "id": f"{source}:{iid}",
                    "source": source,
                    "name": name,
                    "description": desc,
                    "installed": is_in,
                    "data_mode": "mock",
                    "item_id": iid,
                }
            )
        return rows

    out = _build(filter_q=True)
    if not out and qn:
        return _build(filter_q=False)
    return out


def list_market_items(
    workspace: Path,
    asset_store: AssetStore,
    runtime_config: Any,
    *,
    q: str | None,
    source: str | None,
    skillmp_live_rows: list[dict[str, Any]] | None = None,
    skillmp_use_live: bool = False,
    clawhub_live_rows: list[dict[str, Any]] | None = None,
    clawhub_use_live: bool = False,
) -> list[dict[str, Any]]:
    qn = _norm_q(q)
    src = (source or "").strip().lower()
    if src and src not in ALLOWED_SOURCES:
        src = ""
    store = InstalledStore(workspace / "market" / "installed.json")
    merged: list[dict[str, Any]] = []
    if not src or src == "uniflo":
        merged.extend(_uniflo_rows(workspace, asset_store, runtime_config, qn))
    if not src or src == "clawhub":
        if clawhub_use_live and clawhub_live_rows is not None:
            merged.extend(
                _merge_market_by_item_id(
                    clawhub_live_rows,
                    _user_market_rows("clawhub", workspace, store, qn),
                )
            )
        else:
            base_ch = _mock_source_rows("clawhub", store, qn)
            user_ch = _user_market_rows("clawhub", workspace, store, qn)
            merged.extend(_merge_market_by_item_id(base_ch, user_ch))
    if not src or src == "skillmp":
        if skillmp_use_live and skillmp_live_rows is not None:
            merged.extend(skillmp_live_rows)
            merged.extend(_user_market_rows("skillmp", workspace, store, qn))
        else:
            base_sm = _mock_source_rows("skillmp", store, qn)
            user_sm = _user_market_rows("skillmp", workspace, store, qn)
            merged.extend(_merge_market_by_item_id(base_sm, user_sm))
    return merged


def market_install(workspace: Path, source: str, item_id: str) -> tuple[bool, str]:
    s = source.strip().lower()
    iid = item_id.strip()
    if s not in MOCK_INSTALL_SOURCES or not iid:
        return False, "仅支持 clawhub 与 skillmp 的安装标记"
    if s == "skillmp" and resolve_skillmp_api_key():
        if not skillmp_item_id_allowed_live(iid):
            return False, "非法 item_id"
        InstalledStore(workspace / "market" / "installed.json").add(s, iid)
        return True, ""
    if s == "clawhub" and clawhub_live_enabled() and clawhub_slug_install_allowed(iid):
        InstalledStore(workspace / "market" / "installed.json").add(s, iid)
        return True, ""
    allowed = {r["item_id"] for r in MOCK_BY_SOURCE.get(s, [])}
    if iid not in allowed and not user_item_exists(workspace, s, iid):
        return False, "未知条目"
    InstalledStore(workspace / "market" / "installed.json").add(s, iid)
    return True, ""


def market_uninstall(workspace: Path, source: str, item_id: str) -> tuple[bool, str]:
    s = source.strip().lower()
    iid = item_id.strip()
    if s not in MOCK_INSTALL_SOURCES or not iid:
        return False, "仅支持 clawhub / skillmp 的 mock 卸载"
    InstalledStore(workspace / "market" / "installed.json").remove(s, iid)
    return True, ""
