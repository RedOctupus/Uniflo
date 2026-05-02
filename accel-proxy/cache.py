"""In-memory TTL cache with LRU eviction (no Redis)."""

from __future__ import annotations

import hashlib
import json
import threading
import time
from collections import OrderedDict
from typing import Any


class TtlCache:
    """Thread-safe cache: value is (expires_at_epoch, bytes payload)."""

    def __init__(self, max_entries: int, default_ttl_seconds: int) -> None:
        self._max = max(1, max_entries)
        self._default_ttl = max(0, default_ttl_seconds)
        self._data: OrderedDict[str, tuple[float, bytes]] = OrderedDict()
        self._lock = threading.Lock()

    def _evict_expired_unlocked(self, now: float) -> None:
        # OrderedDict is insertion order, not expiry order — scan all keys.
        dead = [k for k, (exp, _) in self._data.items() if exp <= now]
        for k in dead:
            self._data.pop(k, None)

    def get(self, key: str) -> bytes | None:
        now = time.monotonic()
        with self._lock:
            self._evict_expired_unlocked(now)
            if key not in self._data:
                return None
            exp, payload = self._data[key]
            if exp <= now:
                del self._data[key]
                return None
            self._data.move_to_end(key)
            return payload

    def set(self, key: str, payload: bytes, ttl_seconds: int | None = None) -> None:
        ttl = self._default_ttl if ttl_seconds is None else max(0, ttl_seconds)
        if ttl == 0:
            return
        exp = time.monotonic() + ttl
        now = time.monotonic()
        with self._lock:
            self._evict_expired_unlocked(now)
            self._data[key] = (exp, payload)
            self._data.move_to_end(key)
            while len(self._data) > self._max:
                self._data.popitem(last=False)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


def sha256_hex(parts: list[bytes]) -> str:
    h = hashlib.sha256()
    for p in parts:
        h.update(p)
        h.update(b"|")
    return h.hexdigest()


def normalize_json_body(body_dict: dict[str, Any]) -> str:
    return json.dumps(body_dict, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def chat_completion_cache_key(method: str, path: str, body_dict: dict[str, Any]) -> str:
    """Stable key including session_id when present."""
    session = body_dict.get("session_id")
    seed = normalize_json_body(body_dict)
    parts = [
        method.upper().encode(),
        path.encode(),
        str(session).encode() if session is not None else b"",
        seed.encode("utf-8"),
    ]
    return sha256_hex(parts)
