"""Run: python3 test_cache_key.py (no pytest required)."""

from cache import chat_completion_cache_key


def main() -> None:
    a = chat_completion_cache_key(
        "POST",
        "/v1/chat/completions",
        {"model": "x", "messages": [{"role": "user", "content": "hi"}], "session_id": "s1"},
    )
    b = chat_completion_cache_key(
        "POST",
        "/v1/chat/completions",
        {"messages": [{"role": "user", "content": "hi"}], "model": "x", "session_id": "s1"},
    )
    assert a == b, "key should be stable under JSON key reorder"
    c = chat_completion_cache_key(
        "POST",
        "/v1/chat/completions",
        {"model": "x", "messages": [{"role": "user", "content": "hi"}], "session_id": "s2"},
    )
    assert a != c, "different session_id -> different key"
    print("cache key tests ok")


if __name__ == "__main__":
    main()
