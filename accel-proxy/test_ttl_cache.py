"""Run: python3 test_ttl_cache.py"""

import time

from cache import TtlCache


def main() -> None:
    c = TtlCache(max_entries=10, default_ttl_seconds=1)
    c.set("a", b"1", ttl_seconds=1)
    time.sleep(1.05)
    c.set("b", b"2", ttl_seconds=60)
    assert c.get("a") is None, "expired entry should be removed on set()"
    assert c.get("b") == b"2"
    print("ttl cache tests ok")


if __name__ == "__main__":
    main()
