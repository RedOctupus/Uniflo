"""OpenAI-compatible HTTP API server for a fixed uniflo session.

Provides /v1/chat/completions and /v1/models endpoints.
All requests route to a single persistent API session.
"""

from __future__ import annotations

import asyncio
import json as _json
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from aiohttp import web
from loguru import logger

from uniflo.assets.store import AssetStore
from uniflo.config.paths import get_data_dir, get_media_dir
from uniflo.runs.second_level_skills import SecondLevelSkillService
from uniflo.runs.service import RunService, RunStore
from uniflo.trace.store import TraceStore
from uniflo.utils.helpers import safe_filename
from uniflo.utils.media_decode import (
    FileSizeExceeded as _FileSizeExceeded,
    MAX_FILE_SIZE,
    save_base64_data_url as _save_base64_data_url,
)
from uniflo.utils.runtime import EMPTY_FINAL_RESPONSE_MESSAGE
from uniflo.workspaces.service import TaskWorkspaceService

__all__ = (
    "MAX_FILE_SIZE",
    "_FileSizeExceeded",
    "_save_base64_data_url",
    "create_app",
    "handle_chat_completions",
)


API_SESSION_KEY = "api:default"
API_CHAT_ID = "default"


# ---------------------------------------------------------------------------
# Response helpers
# ---------------------------------------------------------------------------


def _error_json(status: int, message: str, err_type: str = "invalid_request_error") -> web.Response:
    return web.json_response(
        {"error": {"message": message, "type": err_type, "code": status}},
        status=status,
    )


def _chat_completion_response(content: str, model: str) -> dict[str, Any]:
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content},
                "finish_reason": "stop",
            }
        ],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }


def _response_text(value: Any) -> str:
    """Normalize process_direct output to plain assistant text."""
    if value is None:
        return ""
    if hasattr(value, "content"):
        return str(getattr(value, "content") or "")
    return str(value)

# ---------------------------------------------------------------------------
# SSE helpers
# ---------------------------------------------------------------------------


def _sse_chunk(delta: str, model: str, chunk_id: str, finish_reason: str | None = None) -> bytes:
    """Format a single OpenAI-compatible SSE chunk."""
    payload = {
        "id": chunk_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "delta": {"content": delta} if delta else {},
                "finish_reason": finish_reason,
            }
        ],
    }
    return f"data: {_json.dumps(payload)}\n\n".encode()


_SSE_DONE = b"data: [DONE]\n\n"

# ---------------------------------------------------------------------------
# Upload helpers
# ---------------------------------------------------------------------------


def _parse_json_content(body: dict) -> tuple[str, list[str]]:
    """Parse JSON request body. Returns (text, media_paths)."""
    messages = body.get("messages")
    if not isinstance(messages, list) or len(messages) != 1:
        raise ValueError("Only a single user message is supported")
    message = messages[0]
    if not isinstance(message, dict) or message.get("role") != "user":
        raise ValueError("Only a single user message is supported")

    user_content = message.get("content", "")
    media_dir = get_media_dir("api")
    media_paths: list[str] = []

    if isinstance(user_content, list):
        text_parts: list[str] = []
        for part in user_content:
            if not isinstance(part, dict):
                continue
            if part.get("type") == "text":
                text_parts.append(part.get("text", ""))
            elif part.get("type") == "image_url":
                url = part.get("image_url", {}).get("url", "")
                if url.startswith("data:"):
                    saved = _save_base64_data_url(url, media_dir)
                    if saved:
                        media_paths.append(saved)
                elif url:
                    raise ValueError(
                        "Remote image URLs are not supported. "
                        "Use base64 data URLs or upload files via multipart/form-data."
                    )
        text = " ".join(text_parts)
    elif isinstance(user_content, str):
        text = user_content
    else:
        raise ValueError("Invalid content format")

    return text, media_paths


async def _parse_multipart(
    request: web.Request,
) -> tuple[str, list[str], str | None, str | None, str | None]:
    """Parse multipart/form-data. Returns (text, media_paths, session_id, model, workspace_id)."""
    media_dir = get_media_dir("api")
    reader = await request.multipart()
    text = ""
    session_id = None
    model = None
    workspace_id = None
    media_paths: list[str] = []

    while True:
        part = await reader.next()
        if part is None:
            break
        if part.name == "message":
            text = (await part.read()).decode("utf-8")
        elif part.name == "session_id":
            session_id = (await part.read()).decode("utf-8").strip()
        elif part.name == "model":
            model = (await part.read()).decode("utf-8").strip()
        elif part.name == "workspace_id":
            workspace_id = (await part.read()).decode("utf-8").strip()
        elif part.name == "files":
            raw = await part.read()
            if len(raw) > MAX_FILE_SIZE:
                raise _FileSizeExceeded(
                    f"File '{part.filename}' exceeds {MAX_FILE_SIZE // (1024 * 1024)}MB limit"
                )
            base = safe_filename(part.filename or "upload.bin")
            filename = f"{uuid.uuid4().hex[:12]}_{base}"
            dest = media_dir / filename
            dest.write_bytes(raw)
            media_paths.append(str(dest))

    if not text:
        text = "请分析上传的文件"

    return text, media_paths, session_id, model, workspace_id


# ---------------------------------------------------------------------------
# Route handlers
# ---------------------------------------------------------------------------


async def handle_chat_completions(request: web.Request) -> web.Response:
    """POST /v1/chat/completions — supports JSON and multipart/form-data."""
    content_type = request.content_type or ""
    if not isinstance(content_type, str):
        content_type = ""

    agent_loop = request.app["agent_loop"]
    timeout_s: float = request.app.get("request_timeout", 120.0)
    model_name: str = request.app.get("model_name", "uniflo")

    stream = False
    try:
        if content_type.startswith("multipart/"):
            text, media_paths, session_id, requested_model, workspace_id = await _parse_multipart(
                request
            )
        else:
            try:
                body = await request.json()
            except Exception:
                return _error_json(400, "Invalid JSON body")
            stream = body.get("stream", False)
            requested_model = body.get("model")
            text, media_paths = _parse_json_content(body)
            session_id = body.get("session_id")
            workspace_id = body.get("workspace_id") or body.get("workspaceId")
    except ValueError as e:
        return _error_json(400, str(e))
    except _FileSizeExceeded as e:
        return _error_json(413, str(e), err_type="invalid_request_error")
    except Exception:
        logger.exception("Error parsing upload")
        return _error_json(413, "File too large or invalid upload")

    if requested_model and requested_model != model_name:
        return _error_json(400, f"Only configured model '{model_name}' is available")

    if workspace_id is not None and not isinstance(workspace_id, str):
        return _error_json(400, "Field 'workspace_id' must be a string when provided")
    workspace_id = workspace_id.strip() if isinstance(workspace_id, str) else None
    if workspace_id:
        if _workspace_service(request).get(workspace_id) is None:
            return _error_json(404, f"Workspace not found: {workspace_id}")

    session_key = (
        f"workspace:{workspace_id}"
        if workspace_id
        else f"api:{session_id}"
        if session_id
        else API_SESSION_KEY
    )
    session_locks: dict[str, asyncio.Lock] = request.app["session_locks"]
    session_lock = session_locks.setdefault(session_key, asyncio.Lock())

    logger.info(
        "API request session_key={} media={} text={} stream={}",
        session_key, len(media_paths), text[:80], stream,
    )
    # -- streaming path --
    if stream:
        resp = web.StreamResponse()
        resp.content_type = "text/event-stream"
        resp.headers["Cache-Control"] = "no-cache"
        resp.headers["Connection"] = "keep-alive"
        await resp.prepare(request)

        chunk_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
        queue: asyncio.Queue[str | None] = asyncio.Queue()
        stream_failed = False
        stream_had_body = False
        outbound_holder: dict[str, Any] = {"msg": None}

        async def _on_stream(token: str) -> None:
            await queue.put(token)

        async def _on_stream_end(*_a: Any, **_kw: Any) -> None:
            await queue.put(None)

        async def _run() -> None:
            nonlocal stream_failed
            try:
                async with session_lock:
                    outbound_holder["msg"] = await asyncio.wait_for(
                        agent_loop.process_direct(
                            content=text,
                            media=media_paths if media_paths else None,
                            session_key=session_key,
                            channel="api",
                            chat_id=API_CHAT_ID,
                            on_stream=_on_stream,
                            on_stream_end=_on_stream_end,
                            workspace_id=workspace_id,
                        ),
                        timeout=timeout_s,
                    )
            except Exception:
                stream_failed = True
                logger.exception("Streaming error for session {}", session_key)
                await queue.put(None)

        task = asyncio.create_task(_run())
        try:
            while True:
                token = await queue.get()
                if token is None:
                    break
                if isinstance(token, str) and token.strip():
                    stream_had_body = True
                await resp.write(_sse_chunk(token, model_name, chunk_id))
        finally:
            if not task.done():
                task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

        if not stream_failed and not stream_had_body:
            tail = _response_text(outbound_holder.get("msg")).strip()
            if tail:
                await resp.write(_sse_chunk(tail, model_name, chunk_id))

        if not stream_failed:
            await resp.write(_sse_chunk("", model_name, chunk_id, finish_reason="stop"))
            await resp.write(_SSE_DONE)
        return resp

    # -- non-streaming path (original logic) --
    _FALLBACK = EMPTY_FINAL_RESPONSE_MESSAGE

    try:
        async with session_lock:
            try:
                response = await asyncio.wait_for(
                    agent_loop.process_direct(
                        content=text,
                        media=media_paths if media_paths else None,
                        session_key=session_key,
                        channel="api",
                        chat_id=API_CHAT_ID,
                        workspace_id=workspace_id,
                    ),
                    timeout=timeout_s,
                )
                response_text = _response_text(response)

                if not response_text or not response_text.strip():
                    logger.warning("Empty response for session {}, retrying", session_key)
                    retry_response = await asyncio.wait_for(
                        agent_loop.process_direct(
                            content=text,
                            media=media_paths if media_paths else None,
                            session_key=session_key,
                            channel="api",
                            chat_id=API_CHAT_ID,
                            workspace_id=workspace_id,
                        ),
                        timeout=timeout_s,
                    )
                    response_text = _response_text(retry_response)
                    if not response_text or not response_text.strip():
                        logger.warning("Empty response after retry, using fallback")
                        response_text = _FALLBACK

            except asyncio.TimeoutError:
                return _error_json(504, f"Request timed out after {timeout_s}s")
            except Exception:
                logger.exception("Error processing request for session {}", session_key)
                return _error_json(500, "Internal server error", err_type="server_error")
    except Exception:
        logger.exception("Unexpected API lock error for session {}", session_key)
        return _error_json(500, "Internal server error", err_type="server_error")

    return web.json_response(_chat_completion_response(response_text, model_name))


async def handle_models(request: web.Request) -> web.Response:
    """GET /v1/models"""
    model_name = request.app.get("model_name", "uniflo")
    return web.json_response(
        {
            "object": "list",
            "data": [
                {
                    "id": model_name,
                    "object": "model",
                    "created": 0,
                    "owned_by": "uniflo",
                }
            ],
        }
    )


async def handle_health(request: web.Request) -> web.Response:
    """GET /health — liveness plus model / workspace paths for the Web UI."""
    model_name = request.app.get("model_name", "uniflo")
    ws = request.app.get("workspace_root")
    return web.json_response(
        {
            "status": "ok",
            "model": model_name,
            "workspace": str(ws) if ws else None,
        }
    )


def _workspace_root(request: web.Request) -> Path:
    return Path(request.app["workspace_root"])


_EXTRA_ROOTS_CACHE: dict[str, Path] | None = None


def _parse_uniflo_web_extra_roots() -> list[dict[str, str]]:
    """Parse UNIFLO_WEB_EXTRA_ROOTS JSON: [{"id","label","path"}, ...]."""
    raw = os.environ.get("UNIFLO_WEB_EXTRA_ROOTS", "").strip()
    if not raw:
        return []
    try:
        data = _json.loads(raw)
    except _json.JSONDecodeError:
        logger.warning("UNIFLO_WEB_EXTRA_ROOTS is not valid JSON; ignoring")
        return []
    if not isinstance(data, list):
        return []
    out: list[dict[str, str]] = []
    reserved = {"workspace", "media", "data", "home"}
    for item in data:
        if not isinstance(item, dict):
            continue
        rid = str(item.get("id", "")).strip()
        label = str(item.get("label", "")).strip()
        path_s = str(item.get("path", "")).strip()
        if not rid or not path_s:
            continue
        if rid.lower() in reserved:
            logger.warning("UNIFLO_WEB_EXTRA_ROOTS: id {!r} reserved; skipped", rid)
            continue
        if not rid.replace("_", "").replace("-", "").isalnum():
            logger.warning("UNIFLO_WEB_EXTRA_ROOTS: invalid id {!r}; skipped", rid)
            continue
        out.append({"id": rid, "label": label or rid, "path": path_s})
    return out


def _get_extra_roots_resolved() -> dict[str, Path]:
    """Resolve env-configured mount points (e.g. synced cloud folders)."""
    global _EXTRA_ROOTS_CACHE
    if _EXTRA_ROOTS_CACHE is not None:
        return _EXTRA_ROOTS_CACHE
    resolved: dict[str, Path] = {}
    for spec in _parse_uniflo_web_extra_roots():
        try:
            path = Path(spec["path"]).expanduser().resolve()
        except OSError:
            continue
        if path.is_dir():
            resolved[spec["id"]] = path
        else:
            logger.warning(
                "UNIFLO_WEB_EXTRA_ROOTS path for {!r} is not a directory: {}",
                spec["id"],
                spec["path"],
            )
    _EXTRA_ROOTS_CACHE = resolved
    return _EXTRA_ROOTS_CACHE


def _resolve_browser_root(request: web.Request, root_id: str | None) -> Path:
    """Allowlisted roots for the Web UI directory browser."""
    rid = (root_id or "workspace").strip()
    rid_lower = rid.lower()
    if rid_lower == "workspace":
        return _workspace_root(request).resolve()
    if rid_lower == "media":
        return get_media_dir().resolve()
    if rid_lower == "data":
        return get_data_dir().resolve()
    if rid_lower == "home":
        return Path.home().resolve()
    extras = _get_extra_roots_resolved()
    if rid in extras:
        return extras[rid]
    raise ValueError(f"Unknown root id: {root_id!r}")


async def handle_runtime_status(request: web.Request) -> web.Response:
    """GET /api/runtime/status — MCP and config facts for the Web UI."""
    loop = request.app["agent_loop"]
    mcp_cfg = getattr(loop, "_mcp_servers", None) or {}
    mcp_names = sorted(mcp_cfg.keys()) if isinstance(mcp_cfg, dict) else []
    mcp_connected = bool(getattr(loop, "_mcp_connected", False))
    restrict = bool(getattr(loop, "restrict_to_workspace", False))
    try:
        from uniflo.config.loader import get_config_path

        cfg_path = str(get_config_path())
    except Exception:
        cfg_path = ""
    return web.json_response(
        {
            "model": request.app.get("model_name"),
            "workspace": str(request.app.get("workspace_root", "")),
            "config_path": cfg_path,
            "mcp_connected": mcp_connected,
            "mcp_servers": mcp_names,
            "restrict_to_workspace": restrict,
            "extra_storage_roots_configured": len(_parse_uniflo_web_extra_roots()),
            "extra_storage_roots_active": len(_get_extra_roots_resolved()),
        }
    )


def _safe_subpath(root: Path, rel: str) -> Path:
    """Resolve a path relative to root; raise ValueError if outside root."""
    root = root.resolve()
    rel = rel.replace("\\", "/").strip("/")
    target = (root / rel).resolve() if rel else root
    target.relative_to(root)
    return target


async def handle_workspace_roots(request: web.Request) -> web.Response:
    """GET /api/workspace/roots — builtin + UNIFLO_WEB_EXTRA_ROOTS mount points."""
    ws = _workspace_root(request).resolve()
    roots: list[dict[str, Any]] = [
        {
            "id": "workspace",
            "source": "builtin",
            "label": "AI 默认工作区",
            "description": "助手和技能共用的主工作目录（最常用）",
            "path": str(ws),
        },
        {
            "id": "media",
            "source": "builtin",
            "label": "聊天与上传缓存",
            "description": "对话里上传的文件、图片等媒体缓存",
            "path": str(get_media_dir().resolve()),
        },
        {
            "id": "data",
            "source": "builtin",
            "label": "程序数据目录",
            "description": "Uniflo 在本机的数据与配置存储",
            "path": str(get_data_dir().resolve()),
        },
        {
            "id": "home",
            "source": "builtin",
            "label": "我的用户文件夹",
            "description": "当前登录用户的家目录（桌面、文档等常见位置）",
            "path": str(Path.home().resolve()),
        },
    ]
    extras_res = _get_extra_roots_resolved()
    for spec in _parse_uniflo_web_extra_roots():
        rid = spec["id"]
        path = extras_res.get(rid)
        roots.append(
            {
                "id": rid,
                "source": "extra",
                "label": spec["label"],
                "description": "环境变量 UNIFLO_WEB_EXTRA_ROOTS 配置的挂载点（如云盘同步目录）",
                "path": str(path) if path else spec["path"],
                "available": path is not None,
            }
        )
    return web.json_response({"roots": roots})


async def handle_workspace_list(request: web.Request) -> web.Response:
    """GET /api/workspace/list?path=&root= — directory listing under an allowlisted root."""
    root_id = request.query.get("root", "workspace")
    if not isinstance(root_id, str):
        root_id = "workspace"
    try:
        base = _resolve_browser_root(request, root_id)
    except ValueError as exc:
        return _error_json(400, str(exc))

    rel = request.query.get("path", "")
    if not isinstance(rel, str):
        rel = ""
    try:
        target = _safe_subpath(base, rel)
    except ValueError:
        return _error_json(403, "Path escapes workspace")

    if not target.exists():
        return _error_json(404, "Path not found")
    if not target.is_dir():
        return _error_json(400, "Not a directory")

    entries: list[dict[str, Any]] = []
    max_entries = 500
    try:
        for child in sorted(target.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower())):
            if len(entries) >= max_entries:
                break
            name = child.name
            if name.startswith("."):
                continue
            try:
                stat = child.stat()
                is_dir = child.is_dir()
                entries.append(
                    {
                        "name": name,
                        "type": "dir" if is_dir else "file",
                        "size": None if is_dir else stat.st_size,
                        "mtime": int(stat.st_mtime),
                    }
                )
            except OSError:
                continue
    except OSError as exc:
        return _error_json(500, str(exc))

    return web.json_response(
        {
            "root": root_id,
            "path": str(Path(rel).as_posix()) if rel else "",
            "root_abs": str(base.resolve()),
            "truncated": len(entries) >= max_entries,
            "entries": entries,
        }
    )


async def handle_workspace_search(request: web.Request) -> web.Response:
    """GET /api/workspace/search?q=&root= — filename substring search (bounded scan)."""
    root_id = request.query.get("root", "workspace")
    if not isinstance(root_id, str):
        root_id = "workspace"
    try:
        root = _resolve_browser_root(request, root_id)
    except ValueError as exc:
        return _error_json(400, str(exc))

    q_raw = request.query.get("q", "")
    q = q_raw.strip().lower() if isinstance(q_raw, str) else ""
    if not q:
        return web.json_response({"data": [], "truncated": False, "scanned": 0, "root": root_id})

    root = root.resolve()
    matches: list[dict[str, Any]] = []
    max_matches = 200
    max_scan = 40_000
    scanned = 0
    try:
        for dirpath, _dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
            for filename in filenames:
                scanned += 1
                if scanned > max_scan or len(matches) >= max_matches:
                    break
                if q not in filename.lower():
                    continue
                filepath = Path(dirpath) / filename
                try:
                    rel = filepath.relative_to(root)
                    stat = filepath.stat()
                    matches.append(
                        {
                            "path": str(rel).replace("\\", "/"),
                            "name": filename,
                            "size": stat.st_size,
                            "mtime": int(stat.st_mtime),
                        }
                    )
                except OSError:
                    continue
            if scanned > max_scan or len(matches) >= max_matches:
                break
    except OSError as exc:
        return _error_json(500, str(exc))

    truncated = scanned >= max_scan or len(matches) >= max_matches
    return web.json_response(
        {"data": matches, "truncated": truncated, "scanned": scanned, "root": root_id}
    )


async def handle_workspace_stats(request: web.Request) -> web.Response:
    """GET /api/workspace/stats?root= — directory size sample and disk usage for the volume."""
    root_id = request.query.get("root", "workspace")
    if not isinstance(root_id, str):
        root_id = "workspace"
    try:
        root = _resolve_browser_root(request, root_id)
    except ValueError as exc:
        return _error_json(400, str(exc))

    root = root.resolve()
    workspace_bytes = 0
    file_count = 0
    max_files = 50_000
    truncated = False
    try:
        for dirpath, _dirnames, filenames in os.walk(root, topdown=True, followlinks=False):
            for filename in filenames:
                if file_count >= max_files:
                    truncated = True
                    break
                filepath = Path(dirpath) / filename
                try:
                    if filepath.is_file():
                        workspace_bytes += filepath.stat().st_size
                        file_count += 1
                except OSError:
                    continue
            if truncated:
                break
    except OSError as exc:
        return _error_json(500, str(exc))

    disk_total = disk_used = disk_free = None
    disk_pct = None
    try:
        du = shutil.disk_usage(str(root))
        disk_total, disk_used, disk_free = du.total, du.used, du.free
        if disk_total:
            disk_pct = int(round(100 * disk_used / disk_total))
    except OSError:
        pass

    return web.json_response(
        {
            "root": root_id,
            "workspace_path": str(root),
            "workspace_bytes": workspace_bytes,
            "file_count": file_count,
            "file_count_truncated": truncated,
            "disk_total_bytes": disk_total,
            "disk_used_bytes": disk_used,
            "disk_free_bytes": disk_free,
            "disk_used_percent": disk_pct,
        }
    )


async def handle_chat_completions_get(request: web.Request) -> web.Response:
    """GET /v1/chat/completions — return JSON instead of a bare 405 page."""
    return web.json_response(
        {
            "error": {
                "message": (
                    "HTTP GET is not supported on /v1/chat/completions. "
                    "Use HTTP POST with Content-Type: application/json."
                ),
                "type": "invalid_request_error",
                "code": 405,
            }
        },
        status=405,
        headers={"Allow": "POST, OPTIONS"},
    )


async def handle_chat_completions_options(request: web.Request) -> web.Response:
    """OPTIONS /v1/chat/completions — CORS preflight for direct browser use."""
    return web.Response(
        status=204,
        headers={
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "POST, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type, Authorization",
            "Access-Control-Max-Age": "86400",
        },
    )


# ---------------------------------------------------------------------------
# Uniflo-native API handlers
# ---------------------------------------------------------------------------


async def _json_body(request: web.Request) -> dict[str, Any] | web.Response:
    try:
        body = await request.json()
    except Exception:
        return _error_json(400, "Invalid JSON body")
    if not isinstance(body, dict):
        return _error_json(400, "JSON body must be an object")
    return body


def _run_service(request: web.Request) -> RunService:
    return request.app["run_service"]


def _trace_store(request: web.Request) -> TraceStore:
    return request.app["trace_store"]


def _second_level_service(request: web.Request) -> SecondLevelSkillService:
    return request.app["second_level_skill_service"]


def _asset_store(request: web.Request) -> AssetStore:
    return request.app["asset_store"]


def _workspace_service(request: web.Request) -> TaskWorkspaceService:
    return request.app["workspace_service"]


async def handle_create_run(request: web.Request) -> web.Response:
    """POST /api/runs.

    Deprecated execution endpoint. Product chat traffic should enter through
    /v1/chat/completions, where Runs are created automatically only after the
    agent enters the tool execution path.
    """
    return _error_json(
        410,
        (
            "POST /api/runs is disabled. Send chat messages to "
            "/v1/chat/completions; Runs are created automatically when the "
            "agent executes tools or Skills."
        ),
    )


async def handle_list_runs(request: web.Request) -> web.Response:
    """GET /api/runs."""
    return web.json_response(
        {"data": [record.to_dict() for record in _run_service(request).store.list()]}
    )


async def handle_get_run(request: web.Request) -> web.Response:
    """GET /api/runs/{run_id}."""
    run_id = request.match_info["run_id"]
    record = _run_service(request).store.get(run_id)
    if record is None:
        return _error_json(404, f"Run not found: {run_id}")
    return web.json_response(record.to_dict())


async def handle_get_run_trace(request: web.Request) -> web.Response:
    """GET /api/runs/{run_id}/trace."""
    run_id = request.match_info["run_id"]
    if _run_service(request).store.get(run_id) is None:
        return _error_json(404, f"Run not found: {run_id}")
    events = _trace_store(request).list_for_run(run_id)
    return web.json_response({"data": [event.to_dict() for event in events]})


async def handle_create_second_level_skill_from_run(request: web.Request) -> web.Response:
    """POST /api/second-level-skills/from-run."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    run_id = body.get("run_id")
    if not isinstance(run_id, str) or not run_id.strip():
        return _error_json(400, "Field 'run_id' must be a non-empty string")
    name = body.get("name")
    description = body.get("description")
    if name is not None and not isinstance(name, str):
        return _error_json(400, "Field 'name' must be a string when provided")
    if description is not None and not isinstance(description, str):
        return _error_json(400, "Field 'description' must be a string when provided")

    try:
        metadata = _second_level_service(request).create_from_run(
            run_id=run_id,
            name=name,
            description=description,
        )
    except KeyError:
        return _error_json(404, f"Run not found: {run_id}")
    except ValueError as exc:
        return _error_json(400, str(exc))
    return web.json_response(metadata)


async def handle_list_second_level_skills(request: web.Request) -> web.Response:
    """GET /api/second-level-skills."""
    return web.json_response({"data": _second_level_service(request).list()})


async def handle_get_second_level_skill(request: web.Request) -> web.Response:
    """GET /api/second-level-skills/{skill_id}."""
    skill_id = request.match_info["skill_id"]
    payload = _second_level_service(request).get(skill_id)
    if payload is None:
        return _error_json(404, f"Second-level Skill not found: {skill_id}")
    return web.json_response(payload)


async def handle_list_assets(request: web.Request) -> web.Response:
    """GET /api/assets."""
    return web.json_response(
        {"data": [record.to_dict() for record in _asset_store(request).list()]}
    )


async def handle_get_asset(request: web.Request) -> web.Response:
    """GET /api/assets/{asset_id}."""
    asset_id = request.match_info["asset_id"]
    record = _asset_store(request).get(asset_id)
    if record is None:
        return _error_json(404, f"Asset not found: {asset_id}")
    return web.json_response(record.to_dict())


async def handle_create_workspace(request: web.Request) -> web.Response:
    """POST /api/workspaces."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    title = body.get("title")
    goal = body.get("goal")
    user_input = body.get("user_input") or body.get("userInput") or goal
    if not isinstance(goal, str) or not goal.strip():
        return _error_json(400, "Field 'goal' must be a non-empty string")
    if title is not None and not isinstance(title, str):
        return _error_json(400, "Field 'title' must be a string when provided")
    if user_input is not None and not isinstance(user_input, str):
        return _error_json(400, "Field 'user_input' must be a string when provided")
    status = body.get("status") or "active"
    if not isinstance(status, str):
        return _error_json(400, "Field 'status' must be a string when provided")
    record = _workspace_service(request).create(
        title=title or goal[:80],
        goal=goal,
        user_input=user_input or goal,
        status=status,
        session_key=body.get("session_key") if isinstance(body.get("session_key"), str) else None,
    )
    _workspace_service(request).bootstrap_workspace(record.id, user_input or goal)
    record = _workspace_service(request).get(record.id) or record
    return web.json_response(record.to_dict(), status=201)


async def handle_list_workspaces(request: web.Request) -> web.Response:
    """GET /api/workspaces."""
    return web.json_response(
        {"data": [record.to_dict() for record in _workspace_service(request).list()]}
    )


async def handle_get_workspace(request: web.Request) -> web.Response:
    """GET /api/workspaces/{workspace_id}."""
    workspace_id = request.match_info["workspace_id"]
    record = _workspace_service(request).get(workspace_id)
    if record is None:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    return web.json_response(record.to_dict())


async def handle_update_workspace(request: web.Request) -> web.Response:
    """PATCH /api/workspaces/{workspace_id}."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    workspace_id = request.match_info["workspace_id"]
    try:
        record = _workspace_service(request).update_fields(
            workspace_id,
            title=body.get("title"),
            goal=body.get("goal"),
            user_input=body.get("user_input") or body.get("userInput"),
            status=body.get("status"),
            session_key=body.get("session_key") or body.get("sessionKey"),
            metadata=body.get("metadata"),
        )
    except KeyError:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    return web.json_response(record.to_dict())


async def handle_add_workspace_context(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/context."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    workspace_id = request.match_info["workspace_id"]
    kind = body.get("kind")
    ref_id = body.get("ref_id") or body.get("refId")
    if kind not in {"asset", "memory", "run"}:
        return _error_json(400, "Field 'kind' must be one of asset, memory, run")
    if not isinstance(ref_id, str) or not ref_id.strip():
        return _error_json(400, "Field 'ref_id' must be a non-empty string")
    status_value = body.get("status") or "recommended"
    if status_value not in {"recommended", "confirmed", "rejected"}:
        return _error_json(400, "Field 'status' must be recommended, confirmed, or rejected")
    metadata = body.get("metadata")
    try:
        record = _workspace_service(request).add_context_ref(
            workspace_id,
            kind=kind,
            ref_id=ref_id,
            status=status_value,
            title=body.get("title") if isinstance(body.get("title"), str) else None,
            description=(
                body.get("description") if isinstance(body.get("description"), str) else None
            ),
            metadata=metadata if isinstance(metadata, dict) else None,
        )
    except KeyError:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    return web.json_response(record.to_dict())


def _context_id_list(body: dict[str, Any]) -> list[str] | None:
    raw = body.get("context_ref_ids") or body.get("contextRefIds")
    if not isinstance(raw, list):
        return None
    values = [str(item).strip() for item in raw if str(item).strip()]
    return values or None


async def handle_list_recommended_workspace_context(request: web.Request) -> web.Response:
    """GET /api/workspaces/{workspace_id}/context/recommended."""
    workspace_id = request.match_info["workspace_id"]
    try:
        refs = _workspace_service(request).list_context_refs(
            workspace_id,
            status="recommended",
            enrich=True,
        )
    except KeyError:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    return web.json_response({"data": refs})


async def handle_batch_workspace_context_status(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/context/confirm|reject."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    context_ref_ids = _context_id_list(body)
    if not context_ref_ids:
        return _error_json(400, "Field 'context_ref_ids' must be a non-empty array")
    action = request.match_info["action"]
    if action not in {"confirm", "reject"}:
        return _error_json(404, "Unknown context action")
    try:
        record = _workspace_service(request).batch_set_context_status(
            request.match_info["workspace_id"],
            context_ref_ids,
            status="confirmed" if action == "confirm" else "rejected",
        )
    except KeyError:
        return _error_json(404, "Workspace or context reference not found")
    return web.json_response(record.to_dict())


async def handle_set_workspace_context_status(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/context/{context_ref_id}/confirm|reject."""
    workspace_id = request.match_info["workspace_id"]
    context_ref_id = request.match_info["context_ref_id"]
    action = request.match_info["action"]
    if action not in {"confirm", "reject"}:
        return _error_json(404, "Unknown context action")
    status_value = "confirmed" if action == "confirm" else "rejected"
    try:
        record = _workspace_service(request).set_context_status(
            workspace_id,
            context_ref_id,
            status_value,
        )
    except KeyError:
        return _error_json(404, "Workspace or context reference not found")
    return web.json_response(record.to_dict())


async def handle_add_workspace_todo(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/todos."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    title = body.get("title")
    if not isinstance(title, str) or not title.strip():
        return _error_json(400, "Field 'title' must be a non-empty string")
    metadata = body.get("metadata")
    try:
        record = _workspace_service(request).add_todo(
            request.match_info["workspace_id"],
            title=title,
            status=body.get("status") if isinstance(body.get("status"), str) else "pending",
            source=body.get("source") if isinstance(body.get("source"), str) else None,
            metadata=metadata if isinstance(metadata, dict) else None,
        )
    except KeyError:
        return _error_json(404, f"Workspace not found: {request.match_info['workspace_id']}")
    return web.json_response(record.to_dict())


async def handle_update_workspace_todo(request: web.Request) -> web.Response:
    """PATCH /api/workspaces/{workspace_id}/todos/{todo_id}."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    try:
        record = _workspace_service(request).update_todo(
            request.match_info["workspace_id"],
            request.match_info["todo_id"],
            title=body.get("title"),
            status=body.get("status"),
            metadata=body.get("metadata"),
        )
    except KeyError:
        return _error_json(404, "Workspace or todo not found")
    return web.json_response(record.to_dict())


async def handle_get_workspace_runs(request: web.Request) -> web.Response:
    """GET /api/workspaces/{workspace_id}/runs."""
    workspace_id = request.match_info["workspace_id"]
    record = _workspace_service(request).get(workspace_id)
    if record is None:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    runs = [
        run.to_dict()
        for run in _run_service(request).store.list()
        if run.workspace_id == workspace_id or run.id in record.run_ids
    ]
    return web.json_response({"data": runs})


async def handle_get_workspace_ledger(request: web.Request) -> web.Response:
    """GET /api/workspaces/{workspace_id}/ledger."""
    workspace_id = request.match_info["workspace_id"]
    try:
        payload = _workspace_service(request).build_execution_ledger(workspace_id)
    except KeyError:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    return web.json_response(payload)


async def handle_run_second_level_skill(request: web.Request) -> web.Response:
    """POST /api/second-level-skills/{skill_id}/run.

    Deprecated execution endpoint. The product path is unified chat plus
    automatic tool/Skill Run tracking, not explicit frontend Skill selection.
    """
    return _error_json(
        410,
        (
            "POST /api/second-level-skills/{skill_id}/run is disabled. Send "
            "chat messages to /v1/chat/completions; the agent discovers and "
            "uses workspace Skills automatically."
        ),
    )


@web.middleware
async def _cors_allow_browser_middleware(request: web.Request, handler):
    """Allow SPA / static frontends to call this API cross-origin."""
    if request.method == "OPTIONS":
        return web.Response(
            status=204,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
                "Access-Control-Allow-Headers": "Content-Type, Authorization, Accept",
                "Access-Control-Max-Age": "86400",
            },
        )
    response = await handler(request)
    response.headers.setdefault("Access-Control-Allow-Origin", "*")
    return response


def _discover_web_dist() -> Path | None:
    """Resolve web/dist (index.html) for serving alongside the API."""
    env = (os.environ.get("UNIFLO_WEB_DIST") or "").strip()
    if env:
        path = Path(env).expanduser().resolve()
        if (path / "index.html").is_file():
            return path
    candidates = [
        Path.cwd() / "web" / "dist",
        Path(__file__).resolve().parents[2] / "web" / "dist",
    ]
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate.resolve()
    return None


def _mount_web_ui(app: web.Application, root: Path) -> None:
    """Register static assets + SPA fallback after all API routes."""
    root = root.resolve()
    assets = root / "assets"
    if assets.is_dir():
        app.router.add_static("/assets", assets)

    async def _web_index(_request: web.Request) -> web.StreamResponse:
        return web.FileResponse(root / "index.html")

    app.router.add_get("/", _web_index)

    async def _web_spa(request: web.Request) -> web.StreamResponse:
        raw = request.match_info.get("tail", "") or ""
        if ".." in raw or raw.startswith("/"):
            raise web.HTTPNotFound()
        rel = raw.strip("/")
        if rel:
            candidate = (root / rel).resolve()
            try:
                candidate.relative_to(root)
            except ValueError:
                raise web.HTTPNotFound() from None
            if candidate.is_file():
                return web.FileResponse(candidate)
        return web.FileResponse(root / "index.html")

    app.router.add_get(r"/{tail:.*}", _web_spa)


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------


def create_app(
    agent_loop, model_name: str = "uniflo", request_timeout: float = 120.0
) -> web.Application:
    """Create the aiohttp application.

    Args:
        agent_loop: An initialized AgentLoop instance.
        model_name: Model name reported in responses.
        request_timeout: Per-request timeout in seconds.
    """
    app = web.Application(
        middlewares=[_cors_allow_browser_middleware],
        client_max_size=20 * 1024 * 1024,
    )
    app["agent_loop"] = agent_loop
    app["model_name"] = model_name
    app["request_timeout"] = request_timeout
    app["session_locks"] = {}  # per-user locks, keyed by session_key
    workspace = Path(getattr(agent_loop, "workspace", Path.home() / ".uniflo" / "workspace"))
    app["workspace_root"] = workspace.resolve()
    run_store = RunStore(workspace / "runs" / "runs.json")
    trace_store = TraceStore(workspace / "trace" / "events.jsonl")
    asset_store = AssetStore(workspace / "assets" / "assets.json")
    app["trace_store"] = trace_store
    app["asset_store"] = asset_store
    app["run_service"] = RunService(store=run_store, trace_store=trace_store)
    app["workspace_service"] = TaskWorkspaceService.for_runtime_workspace(workspace)
    app["second_level_skill_service"] = SecondLevelSkillService(
        root=workspace / "skills" / "second_level",
        run_store=run_store,
    )

    app.router.add_get("/v1/chat/completions", handle_chat_completions_get)
    app.router.add_options("/v1/chat/completions", handle_chat_completions_options)
    app.router.add_post("/v1/chat/completions", handle_chat_completions)
    app.router.add_get("/v1/models", handle_models)
    app.router.add_get("/health", handle_health)
    app.router.add_get("/api/runtime/status", handle_runtime_status)
    app.router.add_get("/api/workspace/roots", handle_workspace_roots)
    app.router.add_get("/api/workspace/list", handle_workspace_list)
    app.router.add_get("/api/workspace/search", handle_workspace_search)
    app.router.add_get("/api/workspace/stats", handle_workspace_stats)
    app.router.add_post("/api/runs", handle_create_run)
    app.router.add_get("/api/runs", handle_list_runs)
    app.router.add_get("/api/runs/{run_id}/trace", handle_get_run_trace)
    app.router.add_get("/api/runs/{run_id}", handle_get_run)
    app.router.add_get("/api/assets", handle_list_assets)
    app.router.add_get("/api/assets/{asset_id}", handle_get_asset)
    app.router.add_post("/api/workspaces", handle_create_workspace)
    app.router.add_get("/api/workspaces", handle_list_workspaces)
    app.router.add_get("/api/workspaces/{workspace_id}", handle_get_workspace)
    app.router.add_patch("/api/workspaces/{workspace_id}", handle_update_workspace)
    app.router.add_post("/api/workspaces/{workspace_id}/context", handle_add_workspace_context)
    app.router.add_get(
        "/api/workspaces/{workspace_id}/context/recommended",
        handle_list_recommended_workspace_context,
    )
    app.router.add_post(
        "/api/workspaces/{workspace_id}/context/{action}",
        handle_batch_workspace_context_status,
    )
    app.router.add_post(
        "/api/workspaces/{workspace_id}/context/{context_ref_id}/{action}",
        handle_set_workspace_context_status,
    )
    app.router.add_post("/api/workspaces/{workspace_id}/todos", handle_add_workspace_todo)
    app.router.add_patch(
        "/api/workspaces/{workspace_id}/todos/{todo_id}",
        handle_update_workspace_todo,
    )
    app.router.add_get("/api/workspaces/{workspace_id}/runs", handle_get_workspace_runs)
    app.router.add_get("/api/workspaces/{workspace_id}/ledger", handle_get_workspace_ledger)
    app.router.add_post(
        "/api/second-level-skills/from-run",
        handle_create_second_level_skill_from_run,
    )
    app.router.add_get("/api/second-level-skills", handle_list_second_level_skills)
    app.router.add_post(
        "/api/second-level-skills/{skill_id}/run",
        handle_run_second_level_skill,
    )
    app.router.add_get(
        "/api/second-level-skills/{skill_id}",
        handle_get_second_level_skill,
    )
    web_dist = _discover_web_dist()
    if web_dist is not None:
        _mount_web_ui(app, web_dist)
        app["web_dist"] = str(web_dist)
    return app
