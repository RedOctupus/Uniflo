"""Accel proxy configuration — env overrides optional."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _env_bool(key: str, default: bool) -> bool:
    raw = os.environ.get(key)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _env_int(key: str, default: int) -> int:
    raw = os.environ.get(key)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip(), 10)
    except ValueError:
        return default


def _env_float(key: str, default: float) -> float:
    raw = os.environ.get(key)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    listen_host: str
    listen_port: int
    upstream_base_url: str
    cache_ttl_seconds: int
    cache_max_entries: int
    enable_response_cache: bool
    enable_multipart_cache: bool
    cache_streaming_completions: bool
    connect_timeout_s: float
    sock_read_non_stream_s: float
    sock_read_stream_s: float
    cors_allow_origins: list[str]
    enable_optional_csv_export: bool
    temp_files_dir: str
    max_body_bytes: int
    max_download_entries: int
    # SearXNG / 联网注入（中间层，不改 Uniflo 业务）
    searxng_api_url: str
    search_timeout_s: float
    search_result_num: int
    websearch_result_cache_ttl_s: int
    websearch_result_cache_max_entries: int
    enable_websearch_injection: bool
    strip_message_time_in_json: bool
    chat_timeout_returns_200: bool


def load_settings() -> Settings:
    origins_raw = os.environ.get("ACCEL_CORS_ORIGINS", "*").strip()
    if origins_raw == "*":
        cors = ["*"]
    else:
        cors = [x.strip() for x in origins_raw.split(",") if x.strip()]
    if not cors:
        cors = ["*"]

    upstream = os.environ.get("ACCEL_UPSTREAM_BASE_URL", "http://127.0.0.1:8900").strip().rstrip("/")
    if not upstream:
        upstream = "http://127.0.0.1:8900"

    searx_raw = os.environ.get("ACCEL_SEARXNG_URL", "http://127.0.0.1:8080/search").strip()
    if not searx_raw:
        searx_raw = "http://127.0.0.1:8080/search"

    return Settings(
        listen_host=os.environ.get("ACCEL_LISTEN_HOST", "127.0.0.1").strip() or "127.0.0.1",
        listen_port=_env_int("ACCEL_LISTEN_PORT", 8001),
        upstream_base_url=upstream,
        cache_ttl_seconds=max(0, _env_int("ACCEL_CACHE_TTL_SECONDS", 600)),
        cache_max_entries=max(1, _env_int("ACCEL_CACHE_MAX_ENTRIES", 256)),
        enable_response_cache=_env_bool("ACCEL_ENABLE_RESPONSE_CACHE", True),
        enable_multipart_cache=_env_bool("ACCEL_ENABLE_MULTIPART_CACHE", False),
        cache_streaming_completions=_env_bool("ACCEL_CACHE_STREAMING_COMPLETIONS", False),
        connect_timeout_s=_env_float("ACCEL_CONNECT_TIMEOUT_S", 5.0),
        sock_read_non_stream_s=_env_float("ACCEL_SOCK_READ_NON_STREAM_S", 30.0),
        sock_read_stream_s=_env_float("ACCEL_SOCK_READ_STREAM_S", 300.0),
        cors_allow_origins=cors,
        enable_optional_csv_export=_env_bool("ACCEL_ENABLE_CSV_EXPORT", True),
        temp_files_dir=os.environ.get("ACCEL_TEMP_FILES_DIR", "").strip()
        or os.path.join(os.path.dirname(__file__), "_accel_temp"),
        max_body_bytes=max(1024 * 1024, _env_int("ACCEL_MAX_BODY_BYTES", 100 * 1024 * 1024)),
        max_download_entries=max(16, _env_int("ACCEL_MAX_DOWNLOAD_ENTRIES", 512)),
        searxng_api_url=searx_raw.rstrip("/"),
        search_timeout_s=max(0.5, _env_float("ACCEL_SEARCH_TIMEOUT_S", 5.0)),
        search_result_num=max(1, min(20, _env_int("ACCEL_SEARCH_RESULT_NUM", 6))),
        websearch_result_cache_ttl_s=max(0, _env_int("ACCEL_WEBSEARCH_RESULT_CACHE_TTL_S", 600)),
        websearch_result_cache_max_entries=max(1, _env_int("ACCEL_WEBSEARCH_RESULT_CACHE_MAX_ENTRIES", 256)),
        enable_websearch_injection=_env_bool("ACCEL_ENABLE_WEBSEARCH_INJECTION", True),
        strip_message_time_in_json=_env_bool("ACCEL_STRIP_MESSAGE_TIME_JSON", True),
        chat_timeout_returns_200=_env_bool("ACCEL_CHAT_TIMEOUT_RETURNS_200", True),
    )
