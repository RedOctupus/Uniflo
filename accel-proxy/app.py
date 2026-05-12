"""
Uniflo accel reverse proxy: FastAPI + aiohttp upstream, TTL cache, SSE passthrough.
"""

from __future__ import annotations

import asyncio
import copy
import json
import re
import time
import uuid
from pathlib import Path
from typing import Any, AsyncIterator

import aiohttp
from aiohttp import ClientTimeout
from fastapi import BackgroundTasks, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from cache import TtlCache, chat_completion_cache_key
from config import Settings, load_settings
from web_enrichment import maybe_enrich_chat_body, strip_message_time_in_completion_payload

_DOWNLOAD_ID_RE = re.compile(r"^[a-f0-9]{16}$")

settings: Settings = load_settings()
_response_cache: TtlCache | None = (
    TtlCache(settings.cache_max_entries, settings.cache_ttl_seconds)
    if settings.enable_response_cache and settings.cache_ttl_seconds > 0
    else None
)

_search_results_cache: TtlCache | None = (
    TtlCache(settings.websearch_result_cache_max_entries, settings.websearch_result_cache_ttl_s)
    if settings.websearch_result_cache_ttl_s > 0
    else None
)

_session: aiohttp.ClientSession | None = None
_session_lock = asyncio.Lock()
_download_store: dict[str, Path] = {}
_download_lock = asyncio.Lock()

HOP_BY_HOP = frozenset(
    {
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailers",
        "transfer-encoding",
        "upgrade",
        "host",
        "content-length",
    }
)


def _sse_openai_progress(model: str, message: str) -> bytes:
    """OpenAI 形 chat.completion.chunk，供 Web 解析 uniflo_progress。"""
    payload = {
        "id": "chatcmpl-accel-preamble",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "delta": {"uniflo_progress": message}, "finish_reason": None}],
    }
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")


def _sse_openai_content(model: str, text: str, *, finish_reason: str | None = None) -> bytes:
    payload = {
        "id": "chatcmpl-accel-fallback",
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [{"index": 0, "delta": {"content": text}, "finish_reason": finish_reason}],
    }
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n".encode("utf-8")


def _client_headers(request: Request) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in request.headers.items():
        if k.lower() in HOP_BY_HOP:
            continue
        out[k] = v
    return out


def _response_headers_from_upstream(h: aiohttp.http_headers.Headers) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in h.items():
        kl = k.lower()
        if kl in HOP_BY_HOP:
            continue
        out[k] = v
    return out


def _timeout_for_request(*, stream: bool) -> ClientTimeout:
    return ClientTimeout(
        connect=settings.connect_timeout_s,
        sock_read=settings.sock_read_stream_s if stream else settings.sock_read_non_stream_s,
        total=None,
    )


async def _get_session() -> aiohttp.ClientSession:
    global _session
    async with _session_lock:
        if _session is not None and not _session.closed:
            return _session
        if _session is not None:
            await _session.close()
        connector = aiohttp.TCPConnector(limit=100, limit_per_host=32, ttl_dns_cache=300)
        _session = aiohttp.ClientSession(connector=connector)
        return _session


async def _close_session() -> None:
    global _session
    async with _session_lock:
        if _session is not None and not _session.closed:
            await _session.close()
        _session = None


async def _upstream_request(
    sess: aiohttp.ClientSession,
    method: str,
    target: str,
    *,
    headers: dict[str, str],
    body: bytes,
    timeout: ClientTimeout,
) -> aiohttp.ClientResponse:
    kw: dict[str, Any] = {"headers": headers, "timeout": timeout, "allow_redirects": False}
    if method == "GET":
        return await sess.get(target, **kw)
    if method == "HEAD":
        return await sess.head(target, **kw)
    if method == "POST":
        return await sess.post(target, data=body or None, **kw)
    if method == "PUT":
        return await sess.put(target, data=body or None, **kw)
    if method == "PATCH":
        return await sess.patch(target, data=body or None, **kw)
    if method == "DELETE":
        return await sess.delete(target, data=body or None, **kw)
    if method == "OPTIONS":
        return await sess.options(target, **kw)
    raise ValueError(method)


def create_app() -> FastAPI:
    app = FastAPI(title="Uniflo Accel Proxy", version="0.1.0")

    if settings.cors_allow_origins == ["*"]:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_credentials=False,
            allow_methods=["*"],
            allow_headers=["*"],
        )
    else:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_allow_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.on_event("startup")
    async def _startup() -> None:
        Path(settings.temp_files_dir).mkdir(parents=True, exist_ok=True)
        await _get_session()

    @app.on_event("shutdown")
    async def _shutdown() -> None:
        await _close_session()

    @app.get("/accel/health")
    async def accel_health() -> dict[str, Any]:
        return {
            "status": "ok",
            "upstream": settings.upstream_base_url,
            "cache_enabled": _response_cache is not None,
            "websearch_injection": settings.enable_websearch_injection,
            "searxng_url": settings.searxng_api_url,
        }

    @app.get("/accel/downloads/{file_id}")
    async def accel_download(file_id: str) -> Response:
        if not _DOWNLOAD_ID_RE.match(file_id):
            return JSONResponse({"error": "invalid_id"}, status_code=400)
        path = _download_store.get(file_id)
        if path is None:
            return JSONResponse({"error": "not_found"}, status_code=404)
        root = Path(settings.temp_files_dir).resolve()
        try:
            resolved = path.resolve()
        except OSError:
            return JSONResponse({"error": "not_found"}, status_code=404)
        try:
            resolved.relative_to(root)
        except ValueError:
            return JSONResponse({"error": "forbidden"}, status_code=403)
        if not resolved.is_file():
            return JSONResponse({"error": "not_found"}, status_code=404)
        data = resolved.read_bytes()
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{file_id}.csv"'},
        )

    @app.api_route("/", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"])
    async def proxy_root(request: Request, background_tasks: BackgroundTasks) -> Response:
        return await _proxy_request(request, background_tasks)

    @app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"])
    async def proxy_catch_all(request: Request, background_tasks: BackgroundTasks) -> Response:
        return await _proxy_request(request, background_tasks)

    return app


async def _proxy_request(request: Request, background_tasks: BackgroundTasks) -> Response:
    sess = await _get_session()
    path = request.url.path or "/"
    target = f"{settings.upstream_base_url.rstrip('/')}{path}"
    if request.url.query:
        target = f"{target}?{request.url.query}"

    method = request.method.upper()
    ctype = request.headers.get("content-type", "").split(";")[0].strip().lower()

    body = await request.body()
    if len(body) > settings.max_body_bytes:
        return JSONResponse(
            {
                "error": {
                    "message": f"Request body exceeds ACCEL_MAX_BODY_BYTES ({settings.max_body_bytes})",
                    "type": "proxy_payload_too_large",
                }
            },
            status_code=413,
        )

    chat_path = method == "POST" and path.rstrip("/").endswith("/v1/chat/completions")
    original_for_cache: dict[str, Any] | None = None
    work_dict: dict[str, Any] | None = None
    if chat_path and ctype == "application/json" and body:
        try:
            loaded = json.loads(body.decode("utf-8"))
            if isinstance(loaded, dict):
                work_dict = loaded
                original_for_cache = copy.deepcopy(loaded)
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass

    stream_body = _request_wants_stream(body, ctype)

    cache_key: str | None = None
    parsed_body: dict[str, Any] | None = None
    if (
        _response_cache
        and method == "POST"
        and path.rstrip("/").endswith("/v1/chat/completions")
        and ctype == "application/json"
        and body
        and not stream_body
        and original_for_cache is not None
    ):
        parsed_body = original_for_cache
        cache_key = chat_completion_cache_key(method, path, original_for_cache)
        cached = _response_cache.get(cache_key)
        if cached is not None:
            return Response(
                content=cached,
                status_code=200,
                media_type="application/json",
                headers={"X-Accel-Cache": "HIT"},
            )

    # 流式 + 联网注入：若先 await 检索再返回响应，浏览器在检索完成前收不到任何字节（表现为「最后一次性弹出」）。
    # 先建立 SSE 并下发首条进度，再在生成器内 await 检索与上游转发。
    stream_preamble = (
        chat_path
        and stream_body
        and work_dict is not None
        and settings.enable_websearch_injection
    )

    if work_dict is not None and settings.enable_websearch_injection and not stream_preamble:
        work_dict, enriched = await maybe_enrich_chat_body(
            work_dict,
            sess,
            settings,
            _search_results_cache,
        )
        if enriched:
            body = json.dumps(work_dict, ensure_ascii=False).encode("utf-8")
            stream_body = _request_wants_stream(body, ctype)

    if (
        _response_cache
        and method == "POST"
        and path.rstrip("/").endswith("/v1/chat/completions")
        and "multipart/form-data" in ctype
        and not settings.enable_multipart_cache
    ):
        stream_body = True

    headers = _client_headers(request)
    # Chat completions may return long-lived SSE even if the client omitted stream:true.
    use_long_read = stream_body or chat_path
    timeout = _timeout_for_request(stream=use_long_read)

    if cache_key is None and original_for_cache is not None and _response_cache and not stream_body:
        cache_key = chat_completion_cache_key(method, path, original_for_cache)

    if parsed_body is None and original_for_cache is not None:
        parsed_body = original_for_cache

    if stream_preamble and work_dict is not None:
        model_name = str(work_dict.get("model") or "uniflo")

        async def stream_with_enrichment() -> AsyncIterator[bytes]:
            yield _sse_openai_progress(
                model_name,
                "联网检索与组装上下文中（accel-proxy，随后转发上游）…",
            )
            wd = copy.deepcopy(work_dict)
            try:
                wd, _ = await maybe_enrich_chat_body(
                    wd,
                    sess,
                    settings,
                    _search_results_cache,
                )
            except Exception as e:
                yield _sse_openai_content(
                    model_name,
                    f"检索或组装请求体失败：{e}",
                    finish_reason="stop",
                )
                yield b"data: [DONE]\n\n"
                return
            b = json.dumps(wd, ensure_ascii=False).encode("utf-8")
            try:
                resp2 = await _upstream_request(
                    sess, method, target, headers=headers, body=b, timeout=timeout
                )
            except (TimeoutError, asyncio.TimeoutError):
                yield _sse_openai_content(
                    model_name,
                    "上游 Uniflo 连接或读超时（accel-proxy）。可增大 ACCEL_SOCK_READ_STREAM_S 等。",
                    finish_reason="stop",
                )
                yield b"data: [DONE]\n\n"
                return
            except (aiohttp.ClientError, OSError) as e:
                yield _sse_openai_content(
                    model_name,
                    f"上游不可用（accel-proxy）：{e}",
                    finish_reason="stop",
                )
                yield b"data: [DONE]\n\n"
                return
            ct2 = resp2.headers.get("Content-Type", "") or ""
            try:
                if "text/event-stream" in ct2.lower():
                    async for chunk in resp2.content.iter_chunked(8192):
                        yield chunk
                else:
                    data = await resp2.read()
                    snippet = data.decode("utf-8", errors="replace")[:4000]
                    yield _sse_openai_content(
                        model_name,
                        f"上游返回非 SSE（HTTP {resp2.status}）：{snippet}",
                        finish_reason="stop",
                    )
                    yield b"data: [DONE]\n\n"
            finally:
                try:
                    resp2.release()
                except Exception:
                    pass

        return StreamingResponse(
            stream_with_enrichment(),
            status_code=200,
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    try:
        resp = await _upstream_request(sess, method, target, headers=headers, body=body, timeout=timeout)
    except (TimeoutError, asyncio.TimeoutError):
        return _friendly_timeout(chat_path)
    except aiohttp.ClientError as e:
        return _friendly_upstream_error(str(e), cache_key)
    except OSError as e:
        return _friendly_upstream_error(str(e), cache_key)
    except ValueError:
        return JSONResponse({"error": {"message": "Unsupported method", "type": "proxy_error"}}, status_code=405)

    ct_out = resp.headers.get("Content-Type", "") or ""
    # Only iterate as stream when upstream declares SSE (not merely stream=true on client).
    is_sse = "text/event-stream" in ct_out.lower()

    if is_sse:

        async def chunks() -> AsyncIterator[bytes]:
            try:
                async for chunk in resp.content.iter_chunked(8192):
                    yield chunk
            finally:
                try:
                    resp.release()
                except Exception:
                    pass

        out_h = _response_headers_from_upstream(resp.headers)
        out_h.setdefault("Cache-Control", "no-cache")
        out_h.setdefault("Connection", "keep-alive")
        out_h["X-Accel-Buffering"] = "no"
        return StreamingResponse(chunks(), status_code=resp.status, headers=out_h)

    try:
        data = await resp.read()
    except aiohttp.ClientError as e:
        try:
            resp.release()
        except Exception:
            pass
        return _friendly_upstream_error(str(e), cache_key)
    try:
        resp.release()
    except Exception:
        pass

    out_h = _response_headers_from_upstream(resp.headers)

    if (
        resp.status == 200
        and "application/json" in ct_out.lower()
        and data
        and settings.strip_message_time_in_json
    ):
        try:
            payload_obj = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            payload_obj = None
        if isinstance(payload_obj, dict):
            payload_obj, stripped = strip_message_time_in_completion_payload(payload_obj)
            if stripped:
                print("[accel-proxy] stripped [Message Time: ...] from assistant content (json)")
                data = json.dumps(payload_obj, ensure_ascii=False).encode("utf-8")

    if (
        _response_cache
        and cache_key
        and resp.status == 200
        and "application/json" in ct_out.lower()
        and data
    ):
        _response_cache.set(cache_key, data)

    res = Response(content=data, status_code=resp.status, headers=out_h)

    if settings.enable_optional_csv_export and resp.status == 200 and cache_key and parsed_body is not None:
        try:
            payload = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            payload = None
        if isinstance(payload, dict):
            background_tasks.add_task(_maybe_export_csv_async, payload)

    return res


def _request_wants_stream(body: bytes, ctype: str) -> bool:
    if ctype != "application/json" or not body:
        return False
    try:
        obj = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False
    if not isinstance(obj, dict):
        return False
    return bool(obj.get("stream"))


def _friendly_timeout(chat_completions_post: bool) -> JSONResponse:
    if chat_completions_post and settings.chat_timeout_returns_200:
        now = int(time.time())
        syn = {
            "id": "accel-timeout-synthetic",
            "object": "chat.completion",
            "created": now,
            "model": "uniflo",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": (
                            "上游 Uniflo 响应超时，代理已中断等待。"
                            "请缩短单次提问、稍后重试，或增大环境变量 ACCEL_SOCK_READ_STREAM_S / ACCEL_SOCK_READ_NON_STREAM_S。"
                        ),
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }
        return JSONResponse(content=json.dumps(syn, ensure_ascii=False), media_type="application/json", status_code=200)

    if chat_completions_post:
        msg = (
            "Upstream request timed out (accel proxy). "
            "POST /v1/chat/completions uses long read timeout (ACCEL_SOCK_READ_STREAM_S); increase if needed."
        )
    else:
        msg = (
            "Upstream request timed out (accel proxy). "
            "Increase ACCEL_SOCK_READ_NON_STREAM_S or ACCEL_CONNECT_TIMEOUT_S."
        )
    return JSONResponse(
        {"error": {"message": msg, "type": "proxy_timeout"}},
        status_code=504,
    )


def _friendly_upstream_error(detail: str, cache_key: str | None) -> JSONResponse | Response:
    if cache_key and _response_cache:
        hit = _response_cache.get(cache_key)
        if hit is not None:
            return Response(
                content=hit,
                status_code=200,
                media_type="application/json",
                headers={"X-Accel-Cache": "STALE-FALLBACK"},
            )
    return JSONResponse(
        {
            "error": {
                "message": (
                    f"Accel proxy could not reach upstream ({settings.upstream_base_url}): {detail}"
                ),
                "type": "proxy_upstream_error",
            }
        },
        status_code=502,
    )


async def _maybe_export_csv_async(payload: dict[str, Any]) -> None:
    """Best-effort markdown table -> CSV in background (optional)."""
    if not settings.enable_optional_csv_export:
        return
    try:
        text = _extract_assistant_text(payload)
    except Exception:
        return
    if not text or "|" not in text:
        return
    try:
        import pandas as pd
    except ImportError:
        return
    lines = [ln.strip() for ln in text.splitlines() if ln.strip().startswith("|")]
    if len(lines) < 2:
        return
    try:
        from io import StringIO

        df = pd.read_csv(StringIO("\n".join(lines)), sep="|", engine="python")
        try:
            df = df.loc[:, ~df.columns.astype(str).str.contains("^Unnamed")]
        except Exception:
            pass
        if df.empty:
            return
    except Exception:
        return
    fid = uuid.uuid4().hex[:16]
    dest = Path(settings.temp_files_dir) / f"{fid}.csv"
    try:
        df.to_csv(dest, index=False)
    except Exception:
        return
    async with _download_lock:
        while len(_download_store) >= settings.max_download_entries:
            try:
                old_id, old_path = next(iter(_download_store.items()))
            except StopIteration:
                break
            del _download_store[old_id]
            try:
                old_path.unlink(missing_ok=True)
            except OSError:
                pass
        _download_store[fid] = dest


def _extract_assistant_text(payload: dict[str, Any]) -> str:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    msg = choices[0].get("message") if isinstance(choices[0], dict) else None
    if not isinstance(msg, dict):
        return ""
    c = msg.get("content")
    return c if isinstance(c, str) else ""


app = create_app()
