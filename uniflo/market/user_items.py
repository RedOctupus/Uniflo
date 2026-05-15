"""工作区市场自定义条目（Clawhub / SkillMp）——SkillsMP 无公开写接口时的本地增删改查。"""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any, Literal

MarketUserSource = Literal["clawhub", "skillmp"]
_USER_SOURCES: frozenset[str] = frozenset({"clawhub", "skillmp"})

_REL_PATH = Path("market") / "user_market_items.json"


def _store_path(workspace: Path) -> Path:
    return workspace / _REL_PATH


def _default_doc() -> dict[str, Any]:
    return {"clawhub": [], "skillmp": []}


def _valid_item_id(s: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,399}", s or ""))


def load_document(workspace: Path) -> dict[str, Any]:
    p = _store_path(workspace)
    if not p.is_file():
        return _default_doc()
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _default_doc()
    if not isinstance(raw, dict):
        return _default_doc()
    out = _default_doc()
    for key in ("clawhub", "skillmp"):
        v = raw.get(key)
        if isinstance(v, list):
            out[key] = [x for x in v if isinstance(x, dict)]
    return out


def _save_document(workspace: Path, doc: dict[str, Any]) -> None:
    p = _store_path(workspace)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def new_generated_item_id(source: MarketUserSource) -> str:
    h = uuid.uuid4().hex[:12]
    return f"ch_u_{h}" if source == "clawhub" else f"sm_u_{h}"


def list_user_items(workspace: Path, source: MarketUserSource) -> list[dict[str, str]]:
    doc = load_document(workspace)
    items = doc.get(source) or []
    good: list[dict[str, str]] = []
    for it in items:
        iid = str(it.get("item_id") or "").strip()
        name = str(it.get("name") or "").strip()
        desc = str(it.get("description") or "").strip()
        if not iid or not _valid_item_id(iid):
            continue
        good.append({"item_id": iid, "name": name or iid, "description": desc})
    return good


def user_item_exists(workspace: Path, source: str, item_id: str) -> bool:
    s = source.strip().lower()
    iid = item_id.strip()
    if s not in _USER_SOURCES or not iid:
        return False
    for it in list_user_items(workspace, s):  # type: ignore[arg-type]
        if it["item_id"] == iid:
            return True
    return False


def create_user_item(
    workspace: Path,
    source: MarketUserSource,
    *,
    name: str,
    description: str = "",
    item_id: str | None = None,
) -> tuple[dict[str, str] | None, str]:
    name_t = name.strip()
    if not name_t:
        return None, "名称不能为空"
    desc_t = (description or "").strip()
    if item_id is not None:
        iid = item_id.strip()
        if not iid:
            return None, "item_id 不能为空"
        if not _valid_item_id(iid):
            return None, "非法 item_id"
    else:
        iid = new_generated_item_id(source)
    doc = load_document(workspace)
    items: list[Any] = list(doc.get(source) or [])
    if any(str(x.get("item_id")) == iid for x in items):
        return None, "item_id 已存在"
    entry = {"item_id": iid, "name": name_t, "description": desc_t}
    items.append(entry)
    doc[source] = items
    _save_document(workspace, doc)
    return entry, ""


def update_user_item(
    workspace: Path,
    source: MarketUserSource,
    item_id: str,
    *,
    name: str | None = None,
    description: str | None = None,
) -> tuple[dict[str, str] | None, str]:
    iid = item_id.strip()
    if not iid:
        return None, "item_id 不能为空"
    doc = load_document(workspace)
    items: list[Any] = list(doc.get(source) or [])
    idx = next((i for i, x in enumerate(items) if str(x.get("item_id")) == iid), -1)
    if idx < 0:
        return None, "未找到该自定义条目"
    cur = dict(items[idx]) if isinstance(items[idx], dict) else {}
    n = cur.get("name", "")
    d = cur.get("description", "")
    if name is not None:
        nt = name.strip()
        if not nt:
            return None, "名称不能为空"
        n = nt
    if description is not None:
        d = description.strip() if isinstance(description, str) else ""
    entry = {"item_id": iid, "name": str(n), "description": str(d)}
    items[idx] = entry
    doc[source] = items
    _save_document(workspace, doc)
    return entry, ""


def delete_user_item(workspace: Path, source: MarketUserSource, item_id: str) -> tuple[bool, str]:
    iid = item_id.strip()
    if not iid:
        return False, "item_id 不能为空"
    doc = load_document(workspace)
    items: list[Any] = list(doc.get(source) or [])
    nxt = [x for x in items if str(x.get("item_id")) != iid]
    if len(nxt) == len(items):
        return False, "未找到该自定义条目"
    doc[source] = nxt
    _save_document(workspace, doc)
    return True, ""
