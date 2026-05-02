"""Short-lived tokens for CSV blobs and proxied download URLs (fancy HTML)."""

from __future__ import annotations

import secrets
import threading
import time
from typing import Any, Literal

TTL_S = 3600

_lock = threading.Lock()
_entries: dict[str, tuple[float, dict[str, Any]]] = {}


def _prune_locked(now: float) -> None:
    dead = [k for k, (exp, _) in _entries.items() if exp < now]
    for k in dead:
        del _entries[k]


def register_csv(blob: bytes, filename: str = "table.csv") -> str:
    token = secrets.token_urlsafe(24)
    now = time.time()
    with _lock:
        _prune_locked(now)
        _entries[token] = (now + TTL_S, {"kind": "csv", "blob": blob, "filename": filename})
    return token


def register_proxy(url: str, kind: Literal["image", "file"]) -> str | None:
    from uniflo.utils.url_safe import is_safe_http_url

    if not is_safe_http_url(url):
        return None
    token = secrets.token_urlsafe(24)
    now = time.time()
    with _lock:
        _prune_locked(now)
        _entries[token] = (now + TTL_S, {"kind": kind, "url": url})
    return token


def get_entry(token: str) -> dict[str, Any] | None:
    now = time.time()
    with _lock:
        _prune_locked(now)
        row = _entries.get(token)
        if not row:
            return None
        exp, data = row
        if exp < now:
            del _entries[token]
            return None
        return dict(data)
