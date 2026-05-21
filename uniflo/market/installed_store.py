"""工作区内「市场安装」记录（仅用于 mock 来源的演示边界）。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(slots=True)
class InstalledStore:
    """持久化路径：``<workspace>/market/installed.json``。"""

    path: Path

    def _read_raw(self) -> dict[str, Any]:
        if not self.path.is_file():
            return {"version": 1, "entries": []}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {"version": 1, "entries": []}
        if not isinstance(data, dict):
            return {"version": 1, "entries": []}
        entries = data.get("entries")
        if not isinstance(entries, list):
            data["entries"] = []
        return data

    def list_keys(self) -> set[tuple[str, str]]:
        out: set[tuple[str, str]] = set()
        for row in self._read_raw().get("entries", []):
            if not isinstance(row, dict):
                continue
            src = str(row.get("source") or "").strip().lower()
            iid = str(row.get("item_id") or "").strip()
            if src and iid:
                out.add((src, iid))
        return out

    def add(self, source: str, item_id: str) -> None:
        source_l = source.strip().lower()
        iid = item_id.strip()
        if not source_l or not iid:
            return
        raw = self._read_raw()
        entries = [e for e in raw.get("entries", []) if isinstance(e, dict)]
        keys = {(str(e.get("source") or "").lower(), str(e.get("item_id") or "")) for e in entries}
        if (source_l, iid) in keys:
            return
        entries.append({"source": source_l, "item_id": iid, "installed_at": _utc_now_iso()})
        raw["entries"] = entries
        raw["version"] = 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def remove(self, source: str, item_id: str) -> None:
        source_l = source.strip().lower()
        iid = item_id.strip()
        raw = self._read_raw()
        entries = [e for e in raw.get("entries", []) if isinstance(e, dict)]
        entries = [
            e
            for e in entries
            if not (str(e.get("source") or "").lower() == source_l and str(e.get("item_id") or "") == iid)
        ]
        raw["entries"] = entries
        raw["version"] = 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(raw, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
