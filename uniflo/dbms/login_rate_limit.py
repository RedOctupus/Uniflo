"""In-process sliding-window rate limiter for DBMS login (local-first; swap for Redis in multi-instance)."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field


@dataclass
class LoginRateLimiter:
    """At most ``max_attempts_per_minute`` login POSTs per key within ``window_s``."""

    max_attempts_per_minute: int
    window_s: float = 60.0
    _by_key: dict[str, deque[float]] = field(default_factory=dict)

    def allow(self, key: str) -> bool:
        if self.max_attempts_per_minute <= 0:
            return True
        now = time.monotonic()
        q = self._by_key.get(key)
        if q is None:
            q = deque()
            self._by_key[key] = q
        cutoff = now - self.window_s
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= self.max_attempts_per_minute:
            return False
        q.append(now)
        return True
