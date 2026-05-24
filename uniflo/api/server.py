"""OpenAI-compatible HTTP API server for a fixed uniflo session.

Provides /v1/chat/completions and /v1/models endpoints.
All requests route to a single persistent API session.
"""

from __future__ import annotations

import asyncio
import hashlib
import json as _json
import os
import shutil
import time
import uuid
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any

import aiohttp
from aiohttp import web
from loguru import logger

from uniflo.assets.service import AssetService
from uniflo.assets.store import AssetStore
from uniflo.config.paths import get_data_dir, get_media_dir
from uniflo.config.schema import Config
from uniflo.data.json_store import read_json, write_json
from uniflo.desktop_organize.service import DesktopOrganizeService, RestoreConflictError
from uniflo.library.api import register_library_routes
from uniflo.library.service import LibraryService
from uniflo.agent.access_policy import ToolAccessPolicy
from uniflo.agent.tool_access import LocalSnapshotConflictError
from uniflo.agent.tools.filesystem import ListDirTool, ReadFileTool
from uniflo.agent.tools.registry import ToolRegistry
from uniflo.agent.tools.search import GlobTool, GrepTool
from uniflo.runs.second_level_skills import SecondLevelSkillService, _MISSING
from uniflo.runs.service import RunService, RunStore
from uniflo.trace.store import TraceStore
from uniflo.utils.helpers import safe_filename
from uniflo.utils.semantic_query_expand import expand_workspace_search_coarse_query
from uniflo.utils.semantic_rerank import (
    attach_previews_to_candidates,
    heuristic_rank_candidates,
    rerank_candidates_by_llm,
    select_rank_pool,
    stable_fallback_items,
)
from uniflo.utils.workspace_search import workspace_search_matches
from uniflo.utils.workspace_search_candidates import collect_candidates, parse_semantic_exts_query
from uniflo.utils.media_decode import (
    MAX_FILE_SIZE,
)
from uniflo.utils.media_decode import (
    FileSizeExceeded as _FileSizeExceeded,
)
from uniflo.utils.media_decode import (
    save_base64_data_url as _save_base64_data_url,
)
from uniflo.utils.runtime import EMPTY_FINAL_RESPONSE_MESSAGE
from uniflo.workspaces.service import TaskWorkspaceService, _workspace_title_transcript_for_llm
from uniflo.workflows.service import WorkflowService

from uniflo.dbms.auth import get_dbms_user_from_token
from uniflo.dbms.chat_persist import persist_chat_completion

__all__ = (
    "MAX_FILE_SIZE",
    "_FileSizeExceeded",
    "_save_base64_data_url",
    "create_app",
    "handle_chat_completions",
)


API_SESSION_KEY = "api:default"
API_CHAT_ID = "default"
_CLIENT_DISCONNECT_ERRORS = (
    getattr(aiohttp.client_exceptions, "ClientConnectionResetError", ConnectionResetError),
    ConnectionResetError,
    BrokenPipeError,
)
_ACTIVE_CHAT_TASKS_KEY = "active_chat_tasks"


def _truthy_request_flag(value: Any, default: bool = True) -> bool:
    """Coerce JSON/form flags; missing key uses *default*."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        s = value.strip().lower()
        if s in ("false", "0", "no", "off"):
            return False
        if s in ("true", "1", "yes", "on"):
            return True
        return default
    return bool(value)


def _disabled_tools_for_search_flags(enable_web: Any, enable_ws: Any) -> frozenset[str]:
    """Tools to hide/block when user disables web or workspace (folder) search."""
    names: list[str] = []
    if not _truthy_request_flag(enable_web, True):
        names.extend(["web_search", "web_fetch"])
    if not _truthy_request_flag(enable_ws, True):
        names.extend(["grep", "glob", "list_dir"])
    return frozenset(names)


def _workspace_root_id_from_value(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    rid = value.strip()
    return rid or None


def _workspace_subpath_from_value(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    subpath = value.strip()
    return subpath or None


def _normalize_workspace_subpath_for_scope(subpath: str | None) -> str | None:
    if not subpath:
        return None
    raw = subpath.strip()
    if not raw:
        return None
    win = PureWindowsPath(raw)
    posix = PurePosixPath(raw.replace("\\", "/"))
    if win.is_absolute() or win.drive or posix.is_absolute():
        raise ValueError("workspace_subpath must be a relative directory path")
    rel = raw.replace("\\", "/").strip("/")
    parts = [part for part in rel.split("/") if part]
    if any(part in (".", "..") for part in parts):
        raise ValueError("workspace_subpath cannot contain '.' or '..' segments")
    return "/".join(parts) if parts else None


def _api_session_key(session_id: str | None) -> str:
    sid = (session_id or "").strip()
    return f"api:{sid}" if sid else API_SESSION_KEY


def _derive_chat_session_status(metadata: dict[str, Any]) -> str:
    if metadata.get("cancelled"):
        return "cancelled"
    checkpoint = metadata.get("runtime_checkpoint")
    if isinstance(checkpoint, dict):
        phase = checkpoint.get("phase")
        if phase in {"streaming", "awaiting_tools", "tools_completed", "final_response"}:
            return "streaming"
    if metadata.get("pending_user_turn"):
        return "interrupted"
    return "idle"


def _chat_session_snapshot(agent_loop: Any, session_id: str) -> dict[str, Any]:
    session_key = _api_session_key(session_id)
    session = agent_loop.sessions.get_or_create(session_key)
    metadata = session.metadata if isinstance(session.metadata, dict) else {}
    runtime_checkpoint = metadata.get("runtime_checkpoint")
    safe_metadata: dict[str, Any] = {
        "pending_user_turn": bool(metadata.get("pending_user_turn")),
    }
    if isinstance(runtime_checkpoint, dict):
        safe_metadata["runtime_checkpoint"] = runtime_checkpoint
    if metadata.get("cancelled"):
        safe_metadata["cancelled"] = True
    return {
        "session_id": session_id,
        "session_key": session_key,
        "messages": list(session.messages),
        "metadata": safe_metadata,
        "status": _derive_chat_session_status(metadata),
    }


# ---------------------------------------------------------------------------
# Response helpers
# ---------------------------------------------------------------------------


def _error_json(status: int, message: str, err_type: str = "invalid_request_error") -> web.Response:
    return web.json_response(
        {"error": {"message": message, "type": err_type, "code": status}},
        status=status,
    )


def _chat_completion_response(
    content: str,
    model: str,
    *,
    uniflo_html: str | None = None,
    uniflo_task_workspace_id: str | None = None,
) -> dict[str, Any]:
    msg: dict[str, Any] = {"role": "assistant", "content": content}
    if uniflo_html:
        msg["uniflo_html"] = uniflo_html
    if uniflo_task_workspace_id:
        msg["uniflo_task_workspace_id"] = uniflo_task_workspace_id
    return {
        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "message": msg,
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


def _sse_chunk(
    model: str,
    chunk_id: str,
    *,
    content: str = "",
    uniflo_progress: str | None = None,
    uniflo_thinking: str | None = None,
    uniflo_heartbeat: bool | str | None = None,
    uniflo_task_workspace_id: str | None = None,
    uniflo_access_request: dict[str, Any] | None = None,
    uniflo_file_blocked: dict[str, Any] | None = None,
    finish_reason: str | None = None,
) -> bytes:
    """Format a single OpenAI-compatible SSE chunk.

    Extended delta keys (Uniflo Web UI):
    - ``uniflo_progress``: tool / status lines (streamed while tools run).
    - ``uniflo_thinking``: model reasoning stream when provider exposes it.
    - ``uniflo_heartbeat``: keep-alive ping while waiting for TTFT or lock (bool or ``\"ping\"``).
    """
    delta: dict[str, Any] = {}
    if content:
        delta["content"] = content
    if uniflo_progress:
        delta["uniflo_progress"] = uniflo_progress
    if uniflo_thinking:
        delta["uniflo_thinking"] = uniflo_thinking
    if uniflo_heartbeat is not None:
        if uniflo_heartbeat is True:
            delta["uniflo_heartbeat"] = "ping"
        else:
            delta["uniflo_heartbeat"] = uniflo_heartbeat
    _tw = (uniflo_task_workspace_id or "").strip()
    if _tw:
        delta["uniflo_task_workspace_id"] = _tw
    if uniflo_access_request:
        delta["uniflo_access_request"] = uniflo_access_request
    if uniflo_file_blocked:
        delta["uniflo_file_blocked"] = uniflo_file_blocked
    payload = {
        "id": chunk_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [
            {
                "index": 0,
                "delta": delta,
                "finish_reason": finish_reason,
            }
        ],
    }
    return f"data: {_json.dumps(payload)}\n\n".encode()


def _env_float_api(key: str, default: float) -> float:
    try:
        raw = os.environ.get(key)
        if raw is None or not str(raw).strip():
            return default
        return float(str(raw).strip())
    except (TypeError, ValueError):
        return default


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
) -> tuple[
    str,
    list[str],
    str | None,
    str | None,
    str | None,
    Any,
    Any,
    str | None,
    str | None,
    bool,
    bool,
]:
    """Parse multipart/form-data."""
    media_dir = get_media_dir("api")
    reader = await request.multipart()
    text = ""
    session_id = None
    model = None
    workspace_id = None
    enable_web: Any = None
    enable_ws: Any = None
    workspace_root_id: str | None = None
    workspace_subpath: str | None = None
    omit_workspace_run_ledger = False
    task_workspace_mode = False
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
        elif part.name == "task_workspace_mode":
            raw = (await part.read()).decode("utf-8").strip().lower()
            task_workspace_mode = raw in ("1", "true", "yes", "on")
        elif part.name == "enable_web_search":
            enable_web = (await part.read()).decode("utf-8").strip()
        elif part.name == "enable_workspace_search":
            enable_ws = (await part.read()).decode("utf-8").strip()
        elif part.name == "workspace_root_id":
            workspace_root_id = _workspace_root_id_from_value((await part.read()).decode("utf-8"))
        elif part.name == "workspace_subpath":
            workspace_subpath = _workspace_subpath_from_value((await part.read()).decode("utf-8"))
        elif part.name == "omit_workspace_run_ledger":
            raw = (await part.read()).decode("utf-8").strip().lower()
            omit_workspace_run_ledger = raw in ("1", "true", "yes", "on")
        elif part.name == "record_workspace_runs":
            raw = (await part.read()).decode("utf-8").strip().lower()
            if raw in ("0", "false", "no", "off"):
                omit_workspace_run_ledger = True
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
        text = "Please analyze the uploaded files."

    return (
        text,
        media_paths,
        session_id,
        model,
        workspace_id,
        enable_web,
        enable_ws,
        workspace_root_id,
        workspace_subpath,
        omit_workspace_run_ledger,
        task_workspace_mode,
    )


def _dbms_chat_store_writes_pg(rt: Config | None) -> bool:
    if rt is None or not getattr(rt, "dbms", None) or not rt.dbms.enabled:
        return False
    return rt.dbms.chat_run_store in ("pg", "both")


async def _run_dbms_chat_persist(
    request: web.Request,
    *,
    session_id_val: Any,
    session_key: str,
    request_text: str,
    response_text: str,
    model_name: str,
    duration_ms: int,
    status: str,
) -> None:
    rt = request.app.get("runtime_config")
    if not _dbms_chat_store_writes_pg(rt):
        return
    user = get_dbms_user_from_token(request)
    uid_s = user.get("sub") if user else None
    if not uid_s:
        return
    try:
        user_uuid = uuid.UUID(str(uid_s))
    except ValueError:
        return
    ext_key = (
        str(session_id_val).strip()
        if session_id_val is not None and str(session_id_val).strip() != ""
        else session_key
    )[:256]
    pool = request.app.get("dbms_pool")
    if pool is None:
        return
    await persist_chat_completion(
        pool,
        user_id=user_uuid,
        external_session_key=ext_key,
        model=model_name,
        request_text=request_text,
        response_text=response_text,
        duration_ms=max(0, duration_ms),
        status=status,
    )


# ---------------------------------------------------------------------------
# Route handlers
# ---------------------------------------------------------------------------


async def handle_chat_completions(request: web.Request) -> web.Response:
    """POST /v1/chat/completions — supports JSON and multipart/form-data."""
    content_type = request.content_type or ""
    if not isinstance(content_type, str):
        content_type = ""

    agent_loop = request.app["agent_loop"]
    timeout_s: float = float(request.app.get("request_timeout", 480.0))
    model_name: str = request.app.get("model_name", "uniflo")
    stream_debug = os.environ.get("UNIFLO_STREAM_DEBUG", "").strip().lower() in ("1", "true", "yes", "on")
    request_t0 = time.monotonic()

    stream = False
    uniflo_render: str | None = None
    enable_web: Any = None
    enable_ws: Any = None
    workspace_root_id: str | None = None
    workspace_subpath: str | None = None
    multipart_suppress_workspace_ledger = False
    json_record_runs_in_workspace: bool | None = None
    task_workspace_mode = False
    try:
        if content_type.startswith("multipart/"):
            (
                text,
                media_paths,
                session_id,
                requested_model,
                workspace_id,
                enable_web,
                enable_ws,
                workspace_root_id,
                workspace_subpath,
                multipart_suppress_workspace_ledger,
                task_workspace_mode,
            ) = await _parse_multipart(
                request,
            )
        else:
            try:
                body = await request.json()
            except Exception:
                return _error_json(400, "Invalid JSON body")
            stream = body.get("stream", False)
            requested_model = body.get("model")
            ur = body.get("uniflo_render")
            uniflo_render = ur if isinstance(ur, str) else None
            text, media_paths = _parse_json_content(body)
            session_id = body.get("session_id")
            workspace_id = body.get("workspace_id") or body.get("workspaceId")
            enable_web = body.get("enable_web_search")
            enable_ws = body.get("enable_workspace_search")
            workspace_root_id = _workspace_root_id_from_value(body.get("workspace_root_id"))
            workspace_subpath = _workspace_subpath_from_value(body.get("workspace_subpath"))
            _rr = body.get("record_runs_in_workspace")
            if _rr is not None:
                if not isinstance(_rr, bool):
                    return _error_json(400, "Field 'record_runs_in_workspace' must be a boolean when provided")
                json_record_runs_in_workspace = _rr
            _twm = body.get("task_workspace_mode")
            if _twm is not None:
                if not isinstance(_twm, bool):
                    return _error_json(400, "Field 'task_workspace_mode' must be a boolean when provided")
                task_workspace_mode = bool(_twm)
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
    if workspace_id and _workspace_service(request).get(workspace_id) is None:
        return _error_json(404, f"Workspace not found: {workspace_id}")

    omit_workspace_run_ledger = bool(workspace_id) and (
        multipart_suppress_workspace_ledger
        or (json_record_runs_in_workspace is False)
    )

    session_key = f"workspace:{workspace_id}" if workspace_id else _api_session_key(session_id)
    session_locks: dict[str, asyncio.Lock] = request.app["session_locks"]
    session_lock = session_locks.setdefault(session_key, asyncio.Lock())

    tools_override: ToolRegistry | None = None
    effective_workspace_root: Path | None = None
    workspace_search_enabled = _truthy_request_flag(enable_ws, True)
    should_scope_workspace = workspace_search_enabled and (
        bool(workspace_subpath)
        or bool(workspace_root_id and workspace_root_id.strip().lower() != "workspace")
    )
    if should_scope_workspace:
        try:
            tools_override, effective_workspace_root = _chat_tools_for_workspace_root(
                agent_loop.tools,
                request,
                workspace_root_id,
                workspace_subpath,
            )
        except ValueError as e:
            return _error_json(400, str(e))
        except FileNotFoundError as e:
            return _error_json(404, str(e))
        except NotADirectoryError as e:
            return _error_json(400, str(e))

    disabled_tools = _disabled_tools_for_search_flags(enable_web, enable_ws)
    if tools_override is not None:
        disabled_tools = disabled_tools | frozenset({"exec"})
    runtime_context_lines: list[str] | None = None
    if effective_workspace_root is not None:
        runtime_context_lines = [
            (
                "Storage browser location selected for this chat: "
                f"{effective_workspace_root}. "
                "The read_file, list_dir, glob, and grep tools are rooted there for this request. "
                "Use those tools for local file access; exec remains restricted to the default workspace."
            )
        ]

    logger.info(
        "API request session_key={} media={} text={} stream={} workspace_root={} disabled_tools={}",
        session_key,
        len(media_paths),
        text[:80],
        stream,
        str(effective_workspace_root) if effective_workspace_root else "workspace",
        sorted(disabled_tools),
    )
    if stream_debug and stream:
        logger.info(
            "UNIFLO_STREAM_DEBUG after_body_parse dt_ms={:.1f} session_key={}",
            (time.monotonic() - request_t0) * 1000,
            session_key,
        )

    # -- streaming path --
    if stream:
        # 整段对话（含工具轮）兜底超时：默认 max(应用配置, 480s)，与默认 request_timeout 8min 对齐
        stream_total_s = _env_float_api(
            "UNIFLO_API_STREAM_TOTAL_TIMEOUT_S",
            max(timeout_s, 480.0),
        )
        resp = web.StreamResponse()
        resp.content_type = "text/event-stream"
        resp.headers["Cache-Control"] = "no-cache"
        resp.headers["Connection"] = "keep-alive"
        resp.headers["Pragma"] = "no-cache"
        # 反向代理（如 nginx）默认会缓冲 SSE，导致浏览器直到缓冲满才显示；显式关闭
        resp.headers["X-Accel-Buffering"] = "no"
        # Do not gzip SSE: small chunks stay buffered and clients see an empty
        # stream until disconnect, which breaks fetch()-based parsers.
        chunk_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"
        await resp.prepare(request)
        # 首包：让浏览器立刻收到进度，避免长时间只显示「正在连接」；真正耗时在首 token / 会话锁。
        await resp.write(
            _sse_chunk(
                model_name,
                chunk_id,
                uniflo_progress="Request accepted, validating session...",
            )
        )
        if stream_debug:
            logger.info(
                "UNIFLO_STREAM_DEBUG first_sse_write dt_ms={:.1f} session_key={}",
                (time.monotonic() - request_t0) * 1000,
                session_key,
            )

        queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
        stream_failed = False
        stream_had_body = False
        stream_had_content = False
        client_disconnected = False
        assistant_draft = ""
        last_checkpoint_at = 0.0
        last_checkpoint_len = 0
        persist_holder: dict[str, Any] = {"t0": None}
        outbound_holder: dict[str, Any] = {"msg": None}
        first_content_event = asyncio.Event()
        first_model_chunk_logged = False
        ttft_warn_s = _env_float_api("UNIFLO_STREAM_TTFT_WARN_S", 30.0)
        draft_checkpoint_interval_s = _env_float_api("UNIFLO_STREAM_DRAFT_CHECKPOINT_INTERVAL_S", 0.5)
        draft_checkpoint_chars = int(_env_float_api("UNIFLO_STREAM_DRAFT_CHECKPOINT_CHARS", 80.0))

        sessions = getattr(agent_loop, "sessions", None)
        if sessions is not None:
            session = sessions.get_or_create(session_key)
            if session.metadata.pop("cancelled", None) is not None:
                sessions.save(session)

        async def _on_api_task_workspace(wid: str) -> None:
            w = (wid or "").strip()
            if w:
                await _enqueue_sse({"uniflo_task_workspace_id": w})

        async def _on_access_request(payload: dict[str, Any]) -> None:
            if isinstance(payload, dict):
                await _enqueue_sse({"uniflo_access_request": payload})

        async def _on_file_blocked(payload: dict[str, Any]) -> None:
            if isinstance(payload, dict):
                await _enqueue_sse({"uniflo_file_blocked": payload})

        async def _enqueue_sse(part: dict[str, Any] | None) -> bool:
            if client_disconnected:
                metrics = request.app.get("_chat_stream_metrics")
                if isinstance(metrics, dict):
                    metrics["dropped_after_disconnect"] = int(metrics.get("dropped_after_disconnect", 0)) + 1
                return False
            await queue.put(part)
            return True

        def _save_draft_checkpoint(*, force: bool = False) -> None:
            nonlocal last_checkpoint_at, last_checkpoint_len
            if not assistant_draft:
                return
            if sessions is None:
                return
            now = time.monotonic()
            if not force:
                if (
                    now - last_checkpoint_at < draft_checkpoint_interval_s
                    and len(assistant_draft) - last_checkpoint_len < draft_checkpoint_chars
                ):
                    return
            session = sessions.get_or_create(session_key)
            session.metadata["runtime_checkpoint"] = {
                "phase": "streaming",
                "assistant_message": {
                    "role": "assistant",
                    "content": assistant_draft,
                },
            }
            sessions.save(session)
            last_checkpoint_at = now
            last_checkpoint_len = len(assistant_draft)

        async def _on_stream(token: str) -> None:
            nonlocal first_model_chunk_logged, assistant_draft
            if token:
                if not first_model_chunk_logged:
                    first_model_chunk_logged = True
                    dt_s = time.monotonic() - request_t0
                    if stream_debug:
                        logger.info(
                            "UNIFLO_STREAM_DEBUG first_model_chunk dt_ms={:.1f} session_key={}",
                            dt_s * 1000,
                            session_key,
                        )
                    elif ttft_warn_s > 0 and dt_s > ttft_warn_s:
                        logger.warning(
                            "First model content chunk slow: {:.1f}s (threshold {}s) session_key={}",
                            dt_s,
                            ttft_warn_s,
                            session_key,
                        )
                assistant_draft += token
                _save_draft_checkpoint()
                await _enqueue_sse({"content": token})

        async def _on_reasoning_token(delta: str) -> None:
            if delta:
                await _enqueue_sse({"uniflo_thinking": delta})

        async def _sse_on_progress(
            content: str,
            *,
            tool_hint: bool = False,
            tool_events: list[dict[str, Any]] | None = None,
        ) -> None:
            lines: list[str] = []
            t = (content or "").strip()
            if t:
                lines.append(t)
            for ev in tool_events or []:
                if not isinstance(ev, dict):
                    continue
                phase = ev.get("phase", "")
                name = ev.get("name") or "?"
                if phase == "start":
                    lines.append(f"Calling tool: {name}")
                elif phase == "end":
                    err = ev.get("error")
                    if err:
                        lines.append(f"Tool finished: {name} (failed)")
                    else:
                        lines.append(f"Tool finished: {name} (completed)")
            if not lines:
                return
            await _enqueue_sse({"uniflo_progress": "\n".join(lines)})

        async def _on_stream_end(*_a: Any, **kw: Any) -> None:
            # 仅最终结束时关闭 SSE；工具轮之间的 resuming=True 不得切断连接。
            if kw.get("resuming"):
                return
            _save_draft_checkpoint(force=True)
            await _enqueue_sse(None)

        lock_wait_max = _env_float_api("UNIFLO_SESSION_LOCK_WAIT_MAX_S", 300.0)
        lock_poll = _env_float_api("UNIFLO_SESSION_LOCK_POLL_S", 1.5)
        wait_msg = (
            os.environ.get(
                "UNIFLO_SESSION_LOCK_WAIT_MESSAGE",
                "Current session is handling the previous request, queued...",
            ).strip()
            or "Current session is handling the previous request, queued..."
        )

        async def _run() -> None:
            nonlocal stream_failed
            deadline = time.monotonic() + max(5.0, lock_wait_max)
            acquired = False
            try:
                while True:
                    try:
                        await asyncio.wait_for(session_lock.acquire(), timeout=lock_poll)
                        acquired = True
                        break
                    except asyncio.TimeoutError:
                        if time.monotonic() >= deadline:
                            stream_failed = True
                            await _enqueue_sse(
                                {
                                    "uniflo_progress": "Queue wait timeout, please try again later.",
                                    "uniflo_heartbeat": True,
                                }
                            )
                            await _enqueue_sse(None)
                            return
                        await _enqueue_sse(
                            {
                                "uniflo_progress": wait_msg,
                                "uniflo_heartbeat": True,
                            }
                        )
                persist_holder["t0"] = time.monotonic()
                await _enqueue_sse({"uniflo_progress": "Validating session and context..."})
                await _enqueue_sse({"uniflo_progress": "Ready, invoking model..."})
                outbound_holder["msg"] = await asyncio.wait_for(
                    agent_loop.process_direct(
                        content=text,
                        media=media_paths if media_paths else None,
                        session_key=session_key,
                        channel="api",
                        chat_id=API_CHAT_ID,
                        on_stream=_on_stream,
                        on_stream_end=_on_stream_end,
                        on_progress=_sse_on_progress,
                        on_reasoning_stream=_on_reasoning_token,
                        disabled_tool_names=disabled_tools,
                        tools=tools_override,
                        runtime_context_lines=runtime_context_lines,
                        workspace_id=workspace_id,
                        omit_workspace_run_ledger=omit_workspace_run_ledger,
                        force_task_workspace=task_workspace_mode,
                        on_api_task_workspace=_on_api_task_workspace,
                        on_access_request=_on_access_request,
                        on_file_blocked=_on_file_blocked,
                    ),
                    timeout=stream_total_s,
                )
            except asyncio.CancelledError:
                await _enqueue_sse(None)
                raise
            except Exception:
                stream_failed = True
                logger.exception("Streaming error for session {}", session_key)
                await _enqueue_sse(None)
            finally:
                if acquired:
                    session_lock.release()

        task = asyncio.create_task(_run())
        active_chat_tasks: dict[str, asyncio.Task[Any]] = request.app[_ACTIVE_CHAT_TASKS_KEY]
        active_chat_tasks[session_key] = task

        def _clear_active_task(done_task: asyncio.Task[Any], *, key: str = session_key) -> None:
            if active_chat_tasks.get(key) is done_task:
                active_chat_tasks.pop(key, None)

        task.add_done_callback(_clear_active_task)
        hb_interval = _env_float_api("UNIFLO_SSE_HEARTBEAT_INTERVAL_S", 1.5)

        async def _ttft_heartbeat() -> None:
            try:
                while not task.done():
                    await asyncio.sleep(hb_interval)
                    if task.done():
                        break
                    if first_content_event.is_set():
                        break
                    await _enqueue_sse({"uniflo_heartbeat": True})
            except asyncio.CancelledError:
                pass

        hb_task = asyncio.create_task(_ttft_heartbeat())
        try:
            while True:
                part = await queue.get()
                if part is None:
                    break
                if isinstance(part, dict):
                    c = (part.get("content") or "").strip()
                    p = (part.get("uniflo_progress") or "").strip()
                    th = (part.get("uniflo_thinking") or "").strip()
                    hb_raw = part.get("uniflo_heartbeat")
                    tw = (part.get("uniflo_task_workspace_id") or "").strip()
                    access_request = part.get("uniflo_access_request") if isinstance(part.get("uniflo_access_request"), dict) else None
                    file_blocked = part.get("uniflo_file_blocked") if isinstance(part.get("uniflo_file_blocked"), dict) else None
                    if c:
                        first_content_event.set()
                        stream_had_content = True
                    if c or p or th or hb_raw is not None or tw or access_request or file_blocked:
                        stream_had_body = True
                    try:
                        await resp.write(
                            _sse_chunk(
                                model_name,
                                chunk_id,
                                content=part.get("content") or "",
                                uniflo_progress=part.get("uniflo_progress"),
                                uniflo_thinking=part.get("uniflo_thinking"),
                                uniflo_heartbeat=(
                                    True if hb_raw is True else (hb_raw if isinstance(hb_raw, str) else None)
                                ),
                                uniflo_task_workspace_id=tw or None,
                                uniflo_access_request=access_request,
                                uniflo_file_blocked=file_blocked,
                            )
                        )
                    except _CLIENT_DISCONNECT_ERRORS:
                        client_disconnected = True
                        marker = getattr(agent_loop, "sse_disconnected", None)
                        if marker is not None and hasattr(marker, "set"):
                            marker.set()
                        logger.info("SSE client disconnected for session {}; chat turn continues", session_key)
                        break
        finally:
            hb_task.cancel()
            try:
                await hb_task
            except asyncio.CancelledError:
                pass
            if not task.done():
                _save_draft_checkpoint(force=True)
            try:
                await task
            except asyncio.CancelledError:
                stream_failed = True
                logger.info("Streaming task cancelled for session {}", session_key)

        persist_out = _response_text(outbound_holder.get("msg")).strip()
        if not client_disconnected:
            try:
                if not stream_failed and not stream_had_content and persist_out:
                    await resp.write(_sse_chunk(model_name, chunk_id, content=persist_out))

                if not stream_failed:
                    await resp.write(_sse_chunk(model_name, chunk_id, finish_reason="stop"))
                    await resp.write(_SSE_DONE)
            except _CLIENT_DISCONNECT_ERRORS:
                marker = getattr(agent_loop, "sse_disconnected", None)
                if marker is not None and hasattr(marker, "set"):
                    marker.set()
                logger.info("SSE client disconnected during final write for session {}", session_key)

        rt = request.app.get("runtime_config")
        if _dbms_chat_store_writes_pg(rt):
            t0 = persist_holder.get("t0")
            dur_ms = int((time.monotonic() - float(t0)) * 1000) if t0 is not None else 0
            st = "failed" if stream_failed else "success"
            asyncio.create_task(
                _run_dbms_chat_persist(
                    request,
                    session_id_val=session_id,
                    session_key=session_key,
                    request_text=text,
                    response_text=persist_out,
                    model_name=model_name,
                    duration_ms=dur_ms,
                    status=st,
                ),
                name="dbms-chat-persist-stream",
            )
        return resp

    # -- non-streaming path（与同 session 流式请求共享锁；等待过久返回 503） --
    _FALLBACK = EMPTY_FINAL_RESPONSE_MESSAGE

    ns_deadline = time.monotonic() + max(5.0, _env_float_api("UNIFLO_SESSION_LOCK_WAIT_MAX_S", 300.0))
    ns_poll = _env_float_api("UNIFLO_SESSION_LOCK_POLL_S", 1.5)
    acquired_ns = False
    response_text = ""
    ns_persist_start: float | None = None
    ns_task_workspace_id: str | None = workspace_id

    async def _on_ns_task_workspace(wid: str) -> None:
        nonlocal ns_task_workspace_id
        w = (wid or "").strip()
        if w:
            ns_task_workspace_id = w

    try:
        while True:
            try:
                await asyncio.wait_for(session_lock.acquire(), timeout=ns_poll)
                acquired_ns = True
                break
            except asyncio.TimeoutError:
                if time.monotonic() >= ns_deadline:
                    return _error_json(
                        503,
                        "Session busy: timed out waiting for the same-session lock. Please try again.",
                        err_type="session_busy",
                    )
        try:
            ns_persist_start = time.monotonic()
            try:
                response = await asyncio.wait_for(
                    agent_loop.process_direct(
                        content=text,
                        media=media_paths if media_paths else None,
                        session_key=session_key,
                        channel="api",
                        chat_id=API_CHAT_ID,
                        disabled_tool_names=disabled_tools,
                        tools=tools_override,
                        runtime_context_lines=runtime_context_lines,
                        workspace_id=workspace_id,
                        omit_workspace_run_ledger=omit_workspace_run_ledger,
                        force_task_workspace=task_workspace_mode,
                        on_api_task_workspace=_on_ns_task_workspace,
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
                            disabled_tool_names=disabled_tools,
                            tools=tools_override,
                            runtime_context_lines=runtime_context_lines,
                            workspace_id=workspace_id,
                            omit_workspace_run_ledger=omit_workspace_run_ledger,
                            force_task_workspace=task_workspace_mode,
                            on_api_task_workspace=_on_ns_task_workspace,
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
        finally:
            if acquired_ns:
                session_lock.release()
    except Exception:
        logger.exception("Unexpected API lock error for session {}", session_key)
        return _error_json(500, "Internal server error", err_type="server_error")

    uniflo_html: str | None = None
    if uniflo_render == "fancy_html":
        try:
            from uniflo.utils.fancy_markdown import markdown_to_fancy_html

            uniflo_html = markdown_to_fancy_html(response_text)
        except ImportError as exc:
            logger.warning("uniflo_html skipped (missing optional deps): {}", exc)
        except Exception:
            logger.exception("uniflo_html render failed")

    rt_ns = request.app.get("runtime_config")
    if ns_persist_start is not None and _dbms_chat_store_writes_pg(rt_ns):
        asyncio.create_task(
            _run_dbms_chat_persist(
                request,
                session_id_val=session_id,
                session_key=session_key,
                request_text=text,
                response_text=response_text,
                model_name=model_name,
                duration_ms=int((time.monotonic() - ns_persist_start) * 1000),
                status="success",
            ),
            name="dbms-chat-persist-ns",
        )
    return web.json_response(
        _chat_completion_response(
            response_text,
            model_name,
            uniflo_html=uniflo_html,
            uniflo_task_workspace_id=ns_task_workspace_id,
        )
    )


async def handle_get_chat_session(request: web.Request) -> web.Response:
    """GET /api/chat/sessions/{session_id} — read-only API chat resume snapshot."""
    session_id = request.match_info["session_id"]
    if not session_id or not session_id.strip():
        return _error_json(400, "Missing session_id")
    agent_loop = request.app["agent_loop"]
    if not hasattr(agent_loop, "sessions"):
        return _error_json(503, "Session storage unavailable")
    return web.json_response(_chat_session_snapshot(agent_loop, session_id))


async def handle_cancel_chat_session(request: web.Request) -> web.Response:
    """POST /api/chat/sessions/{session_id}/cancel — explicit user cancellation."""
    session_id = request.match_info["session_id"]
    if not session_id or not session_id.strip():
        return _error_json(400, "Missing session_id")
    session_key = _api_session_key(session_id)
    agent_loop = request.app["agent_loop"]
    if not hasattr(agent_loop, "sessions"):
        return _error_json(503, "Session storage unavailable")

    session = agent_loop.sessions.get_or_create(session_key)
    session.metadata["cancelled"] = True
    agent_loop.sessions.save(session)

    task = request.app[_ACTIVE_CHAT_TASKS_KEY].get(session_key)
    cancelled = False
    if task is not None and not task.done():
        task.cancel()
        cancelled = True
        try:
            await task
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.debug("Cancelled chat task ended with an error for session {}", session_key, exc_info=True)
    session = agent_loop.sessions.get_or_create(session_key)
    session.metadata["cancelled"] = True
    session.metadata.pop("pending_user_turn", None)
    session.metadata.pop("runtime_checkpoint", None)
    agent_loop.sessions.save(session)
    payload = _chat_session_snapshot(agent_loop, session_id)
    payload["cancelled_active_task"] = cancelled
    return web.json_response(payload)


async def handle_render_markdown(request: web.Request) -> web.Response:
    """POST /api/render/markdown — body ``{ "markdown": "..." }`` returns ``{ "html": "..." }``."""
    ct = request.content_type or ""
    if "json" not in ct:
        return _error_json(400, "Content-Type must be application/json")
    try:
        body = await request.json()
    except Exception:
        return _error_json(400, "Invalid JSON body")
    if not isinstance(body, dict):
        return _error_json(400, "Body must be a JSON object")
    text = body.get("markdown")
    if text is None:
        text = body.get("text", "")
    if not isinstance(text, str):
        return _error_json(400, "markdown must be a string")
    rt = request.app.get("runtime_config")
    max_chars = 500_000
    if rt is not None and getattr(rt, "api", None) is not None:
        max_chars = int(rt.api.markdown_render_max_chars)
    if len(text) > max_chars:
        return _error_json(
            413,
            f"markdown exceeds maximum length ({max_chars} characters)",
            err_type="payload_too_large",
        )
    try:
        from uniflo.utils.fancy_markdown import markdown_to_fancy_html

        html = markdown_to_fancy_html(text)
    except ImportError as exc:
        logger.warning("POST /api/render/markdown: missing deps: {}", exc)
        return web.json_response({"html": None, "available": False})
    except Exception:
        logger.exception("POST /api/render/markdown failed")
        return _error_json(500, "Render failed", err_type="server_error")
    return web.json_response({"html": html})


async def handle_voice_corrections_get(request: web.Request) -> web.Response:
    """GET /api/voice-corrections — speech ASR correction pairs from disk."""
    pairs = request.app["workspace_service"].memory_store.read_voice_corrections()
    return web.json_response({"pairs": pairs})


async def handle_voice_corrections_put(request: web.Request) -> web.Response:
    """PUT /api/voice-corrections — replace pairs (validated and capped server-side)."""
    if "json" not in (request.content_type or ""):
        return _error_json(400, "Content-Type must be application/json")
    try:
        body = await request.json()
    except Exception:
        return _error_json(400, "Invalid JSON body")
    if not isinstance(body, dict):
        return _error_json(400, "Body must be a JSON object")
    pairs = body.get("pairs")
    if pairs is None:
        pairs = []
    if not isinstance(pairs, list):
        return _error_json(400, "pairs must be an array")
    count = request.app["workspace_service"].memory_store.write_voice_corrections(pairs)
    return web.json_response({"ok": True, "count": count})


async def handle_github_issue_watch_poll(request: web.Request) -> web.Response:
    """GET /api/github-issue-watch/poll — new Issues since last flush."""
    runner = request.app.get("github_issue_watch")
    if runner is None or not getattr(runner, "enabled", False):
        return web.json_response({"enabled": False, "events": []})
    events = await runner.peek_and_flush_outbox()
    return web.json_response({"enabled": True, "events": events})


async def handle_fancy_download(request: web.Request) -> web.Response:
    """GET /api/fancy/download?id=<token> — CSV blob or proxied http(s) file."""
    if request.method != "GET":
        return _error_json(405, "Method not allowed")
    token = request.query.get("id") or request.query.get("token")
    if not token:
        return _error_json(400, "Missing id")
    from urllib.parse import unquote, urlparse

    from uniflo.utils.fancy_store import get_entry
    from uniflo.utils.url_safe import is_safe_http_url

    entry = get_entry(token)
    if not entry:
        return _error_json(404, "Invalid or expired download")

    kind = entry.get("kind")
    if kind == "csv":
        blob = entry.get("blob") or b""
        fn = entry.get("filename") or "table.csv"
        return web.Response(
            body=blob,
            headers={
                "Content-Type": "text/csv; charset=utf-8",
                "Content-Disposition": f'attachment; filename="{fn}"',
            },
        )

    if kind in ("image", "file"):
        url = (entry.get("url") or "").strip()
        if not is_safe_http_url(url):
            return _error_json(400, "Invalid URL")
        timeout = aiohttp.ClientTimeout(total=90, sock_read=60)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(url) as resp:
                    if resp.status >= 400:
                        return _error_json(502, f"Upstream HTTP {resp.status}")
                    ct = resp.headers.get("Content-Type", "application/octet-stream")
                    if ct:
                        ct = ct.split(";")[0].strip()
                    else:
                        ct = "application/octet-stream"
                    data = await resp.read()
        except asyncio.TimeoutError:
            return _error_json(504, "Download timed out")
        except aiohttp.ClientError as exc:
            return _error_json(502, str(exc) or "Download failed")

        if len(data) > 25 * 1024 * 1024:
            return _error_json(413, "File too large")
        path = urlparse(url).path
        name = unquote(path.rsplit("/", 1)[-1] or "download")
        if kind == "image" and not (ct or "").startswith("image/"):
            if "octet" in (ct or ""):
                pass
        return web.Response(
            body=data,
            headers={
                "Content-Type": ct,
                "Content-Disposition": f'attachment; filename="{name}"',
            },
        )

    return _error_json(400, "Unknown asset kind")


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


def _library_service(request: web.Request) -> LibraryService:
    return request.app["library_service"]


def _desktop_organize_service(request: web.Request) -> DesktopOrganizeService:
    return request.app["desktop_organize_service"]


_EXTRA_ROOTS_CACHE: dict[str, Path] | None = None


def _parse_uniflo_web_extra_roots() -> list[dict[str, str]]:
    """Parse UNIFLO_WEB_EXTRA_ROOTS JSON: [{\"id\",\"label\",\"path\"}, ...]."""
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
    """Resolve env-configured mount points (e.g. synced cloud folders). Cached per process."""
    global _EXTRA_ROOTS_CACHE
    if _EXTRA_ROOTS_CACHE is not None:
        return _EXTRA_ROOTS_CACHE
    resolved: dict[str, Path] = {}
    for spec in _parse_uniflo_web_extra_roots():
        try:
            p = Path(spec["path"]).expanduser().resolve()
        except OSError:
            continue
        if p.is_dir():
            resolved[spec["id"]] = p
        else:
            logger.warning("UNIFLO_WEB_EXTRA_ROOTS path for {!r} is not a directory: {}", spec["id"], spec["path"])
    _EXTRA_ROOTS_CACHE = resolved
    return _EXTRA_ROOTS_CACHE


def _custom_roots_path(request: web.Request) -> Path:
    return _workspace_root(request) / "workspace" / "storage_roots.json"


def _normalize_root_id(value: Any) -> str:
    raw = str(value or "").strip().lower()
    cleaned = "".join(ch if ch.isalnum() or ch in {"_", "-"} else "-" for ch in raw)
    return cleaned.strip("-_")


def _read_custom_roots(request: web.Request) -> list[dict[str, str]]:
    raw = read_json(_custom_roots_path(request), [])
    if not isinstance(raw, list):
        return []
    roots: list[dict[str, str]] = []
    reserved = {"workspace", "media", "data", "home"}
    for item in raw:
        if not isinstance(item, dict):
            continue
        rid = _normalize_root_id(item.get("id"))
        label = str(item.get("label") or rid).strip()
        path_s = str(item.get("path") or "").strip()
        if not rid or not path_s or rid in reserved:
            continue
        roots.append({"id": rid, "label": label or rid, "path": path_s})
    return roots


def _write_custom_roots(request: web.Request, roots: list[dict[str, str]]) -> None:
    write_json(_custom_roots_path(request), roots)


def _resolve_custom_roots(request: web.Request) -> dict[str, Path]:
    resolved: dict[str, Path] = {}
    for spec in _read_custom_roots(request):
        try:
            path = Path(spec["path"]).expanduser().resolve()
        except OSError:
            continue
        if path.is_dir():
            resolved[spec["id"]] = path
    return resolved


def _new_custom_root_id(request: web.Request, label: str, path: Path) -> str:
    base = _normalize_root_id(label) or _normalize_root_id(path.name) or "root"
    rid = f"custom-{base}"
    existing = {item["id"] for item in _read_custom_roots(request)}
    existing.update({"workspace", "media", "data", "home"})
    existing.update(item["id"] for item in _parse_uniflo_web_extra_roots())
    if rid not in existing:
        return rid
    for index in range(2, 1000):
        candidate = f"{rid}-{index}"
        if candidate not in existing:
            return candidate
    return f"custom-root-{uuid.uuid4().hex[:8]}"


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
    custom = _resolve_custom_roots(request)
    if rid in custom:
        return custom[rid]
    raise ValueError(f"Unknown root id: {root_id!r}")


def _query_flag(val: str | None) -> bool:
    if not isinstance(val, str):
        return False
    return val.strip().lower() in ("1", "true", "yes", "on")


def _workspace_abs_path_under_root(abs_path: str, root_path: Path) -> bool:
    try:
        p = Path(abs_path).expanduser().resolve()
        root = root_path.resolve()
    except OSError:
        return False
    try:
        return bool(p.is_relative_to(root))
    except AttributeError:
        try:
            p.relative_to(root)
            return True
        except ValueError:
            return False


_SEMANTIC_MAX_CANDIDATES = 72


def _semantic_search_llm_timeouts() -> tuple[float, float]:
    """(expand_llm_timeout_s, rerank_llm_timeout_s).

    Override with env ``UNIFLO_SEMANTIC_EXPAND_TIMEOUT_S`` / ``UNIFLO_SEMANTIC_RERANK_TIMEOUT_S`` (seconds, min 8).
    """
    out: list[float] = []
    for env_key, default in (
        ("UNIFLO_SEMANTIC_EXPAND_TIMEOUT_S", 30.0),
        ("UNIFLO_SEMANTIC_RERANK_TIMEOUT_S", 75.0),
    ):
        raw = os.environ.get(env_key)
        if raw is None or not str(raw).strip():
            out.append(default)
            continue
        try:
            v = float(raw)
            out.append(v if v >= 8.0 else default)
        except (TypeError, ValueError):
            out.append(default)
    return out[0], out[1]


def _chat_tools_for_workspace_root(
    base_tools: ToolRegistry,
    request: web.Request,
    root_id: str | None,
    subpath: str | None = None,
) -> tuple[ToolRegistry | None, Path | None]:
    """Return per-request read/search tools rooted at the selected folder scope."""
    rel = _normalize_workspace_subpath_for_scope(subpath)
    if not rel and (not root_id or root_id.strip().lower() == "workspace"):
        return None, None

    base = _resolve_browser_root(request, root_id or "workspace")
    root = _safe_subpath(base, rel or "")
    if not root.exists():
        raise FileNotFoundError("workspace_subpath does not exist")
    if not root.is_dir():
        raise NotADirectoryError("workspace_subpath must point to a directory")
    tools = base_tools.clone()
    loop = request.app.get("agent_loop")
    base_policy = getattr(loop, "access_policy", None)
    if isinstance(base_policy, ToolAccessPolicy):
        policy = base_policy.scoped_read_search_only(root)
    else:
        policy = ToolAccessPolicy.build(workspace=_workspace_root(request)).scoped_read_search_only(root)
    workspace = root
    tools.register(ReadFileTool(workspace=workspace, access_policy=policy))
    tools.register(ListDirTool(workspace=workspace, access_policy=policy))
    tools.register(GlobTool(workspace=workspace, access_policy=policy))
    tools.register(GrepTool(workspace=workspace, access_policy=policy))
    return tools, root


def _runtime_transcription_flags(rt: Config | None) -> dict[str, Any]:
    """Non-secret booleans for Web UI (e.g. 提炼页) — aligns with AgentLoop._transcribe_av_media_for_prompt."""
    env_override = (os.environ.get("UNIFLO_TRANSCRIPTION_PROVIDER") or "").strip().lower()
    cfg_provider = "openai"
    if rt is not None:
        ch = getattr(rt, "channels", None)
        if ch is not None:
            raw = getattr(ch, "transcription_provider", None)
            if isinstance(raw, str) and raw.strip():
                cfg_provider = raw.strip().lower()
    effective = env_override or cfg_provider
    openai = bool((os.environ.get("OPENAI_API_KEY") or "").strip())
    groq = bool((os.environ.get("GROQ_API_KEY") or "").strip())
    legacy_volc = (
        effective.startswith("volcengine")
        or effective
        in frozenset({"byte", "bytedance", "volcengine-flash", "volcengine_auc", "volcengine", "volcengine_standard"})
    )
    if legacy_volc:
        any_backend = openai or groq
    elif effective == "groq":
        any_backend = groq
    elif effective == "openai":
        any_backend = openai
    else:
        any_backend = openai or groq
    return {
        "env_override": env_override or None,
        "config_provider": cfg_provider,
        "effective_provider": effective,
        "openai_api_key_set": openai,
        "groq_api_key_set": groq,
        "any_backend_configured": any_backend,
    }


async def handle_runtime_status(request: web.Request) -> web.Response:
    """GET /api/runtime/status — MCP and config facts for the Web UI (no secrets)."""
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
    dbms_payload: dict[str, Any] = {
        "enabled": False,
        "require_auth_for_chat": False,
        "ui_auth_scope": "off",
        "allow_public_registration": False,
        "chat_run_store": "json",
        "workspace_write_requires_admin": False,
        "login_rate_limit_per_minute": 0,
    }
    rt = request.app.get("runtime_config")
    if rt is not None and getattr(rt, "dbms", None) is not None:
        d = rt.dbms
        dbms_payload = {
            "enabled": bool(d.enabled),
            "require_auth_for_chat": bool(d.require_auth_for_chat),
            "ui_auth_scope": str(d.ui_auth_scope),
            "allow_public_registration": bool(getattr(d, "allow_public_registration", False)),
            "chat_run_store": str(getattr(d, "chat_run_store", "json")),
            "workspace_write_requires_admin": bool(getattr(d, "workspace_write_requires_admin", False)),
            "login_rate_limit_per_minute": int(getattr(d, "login_rate_limit_per_minute", 0)),
        }
    cors_mode = "wildcard"
    if rt is not None and getattr(rt, "api", None) is not None:
        o = list(getattr(rt.api, "cors_allow_origins", []) or [])
        if o and o != ["*"]:
            cors_mode = "allowlist"
    guard_sl = bool(getattr(getattr(loop, "_tools_config", None), "guard_second_level_writes", False))
    access_policy = getattr(loop, "access_policy", None)
    tool_access = access_policy.describe() if isinstance(access_policy, ToolAccessPolicy) else None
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
            "dbms": dbms_payload,
            "cors_mode": cors_mode,
            "guard_second_level_writes": guard_sl,
            "tool_access": tool_access,
            "transcription": _runtime_transcription_flags(rt),
        }
    )


def _get_tool_access_service(request: web.Request) -> Any:
    svc = request.app.get("tool_access_service")
    if svc is None:
        loop = request.app.get("agent_loop")
        svc = getattr(loop, "tool_access", None)
    if svc is None:
        raise RuntimeError("tool access service unavailable")
    return svc


async def handle_tool_access_request_get(request: web.Request) -> web.Response:
    request_id = request.match_info.get("request_id", "").strip()
    try:
        payload = _get_tool_access_service(request).get_request(request_id)
    except KeyError:
        return _error_json(404, "Tool access request not found")
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response({"ok": True, "request": payload})


async def handle_tool_access_decision(request: web.Request) -> web.Response:
    request_id = request.match_info.get("request_id", "").strip()
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    approved = bool(body.get("approved"))
    user = request.get("dbms_user")
    approved_by = None
    if isinstance(user, dict):
        approved_by = str(user.get("id") or user.get("username") or "") or None
    try:
        svc = _get_tool_access_service(request)
        session_grant_payload = body.get("session_grant")
        session_grant = None
        if approved and isinstance(session_grant_payload, dict):
            session_grant = svc.create_session_grant_for_request(
                request_id,
                kind=str(session_grant_payload.get("kind") or ""),
                roots=[
                    str(path)
                    for path in (session_grant_payload.get("roots") or [])
                    if str(path).strip()
                ],
                operations=[
                    str(op)
                    for op in (session_grant_payload.get("operations") or [])
                    if str(op).strip()
                ],
                created_by=approved_by,
            )
        grant = svc.decide(
            request_id,
            approved=approved,
            approved_by=approved_by,
        )
    except KeyError:
        return _error_json(404, "Tool access request not found")
    except ValueError as exc:
        return _error_json(400, str(exc))
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response(
        {
            "ok": True,
            "grant": grant.to_dict(),
            "session_grant": session_grant.to_dict() if session_grant is not None else None,
        }
    )


async def handle_tool_access_grants(request: web.Request) -> web.Response:
    session_key = request.query.get("session_key")
    try:
        grants = _get_tool_access_service(request).list_session_grants(session_key=session_key)
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response({"ok": True, "grants": grants})


async def handle_tool_access_grant_create(request: web.Request) -> web.Response:
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    user = request.get("dbms_user")
    created_by = None
    if isinstance(user, dict):
        created_by = str(user.get("id") or user.get("username") or "") or None
    try:
        grant = _get_tool_access_service(request).create_session_grant(
            kind=str(body.get("kind") or ""),
            session_key=str(body.get("session_key") or "") or None,
            roots=[str(path) for path in (body.get("roots") or []) if str(path).strip()],
            operations=[str(op) for op in (body.get("operations") or []) if str(op).strip()],
            created_by=created_by,
        )
    except ValueError as exc:
        return _error_json(400, str(exc))
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response({"ok": True, "grant": grant.to_dict()})


async def handle_tool_access_grant_delete(request: web.Request) -> web.Response:
    grant_id = request.match_info.get("grant_id", "").strip()
    try:
        grant = _get_tool_access_service(request).delete_session_grant(grant_id)
    except KeyError:
        return _error_json(404, "Tool access grant not found")
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response({"ok": True, "grant": grant})


async def handle_tool_access_grants_revoke_session(request: web.Request) -> web.Response:
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    session_key = str(body.get("session_key") or "").strip() or None
    try:
        count = _get_tool_access_service(request).revoke_session_grants(session_key=session_key)
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response({"ok": True, "revoked": count})


async def handle_tool_access_file_blocked_decision(request: web.Request) -> web.Response:
    event_id = request.match_info.get("event_id", "").strip()
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    retry = bool(body.get("retry"))
    try:
        retry_value = _get_tool_access_service(request).decide_file_blocked(
            event_id,
            retry=retry,
        )
    except KeyError:
        return _error_json(404, "File blocked event not found")
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response({"ok": True, "retry": retry_value})


async def handle_tool_access_snapshots(request: web.Request) -> web.Response:
    try:
        limit = int(request.query.get("limit", "50"))
        offset = int(request.query.get("offset", "0"))
    except ValueError:
        return _error_json(400, "limit and offset must be integers")
    try:
        items = _get_tool_access_service(request).snapshots.list_snapshots(limit=limit, offset=offset)
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response({"ok": True, "snapshots": items})


async def handle_tool_access_snapshot_get(request: web.Request) -> web.Response:
    snapshot_id = request.match_info.get("snapshot_id", "").strip()
    try:
        payload = _get_tool_access_service(request).snapshots.get_public_snapshot(snapshot_id)
    except KeyError:
        return _error_json(404, "Snapshot not found")
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response({"ok": True, "snapshot": payload})


async def handle_tool_access_snapshot_restore(request: web.Request) -> web.Response:
    snapshot_id = request.match_info.get("snapshot_id", "").strip()
    try:
        payload = _get_tool_access_service(request).snapshots.restore_snapshot(snapshot_id)
    except KeyError:
        return _error_json(404, "Snapshot not found")
    except LocalSnapshotConflictError as exc:
        return web.json_response({"ok": False, "conflicts": exc.conflicts}, status=409)
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response({"ok": True, "snapshot": payload})


async def handle_tool_access_snapshot_delete(request: web.Request) -> web.Response:
    snapshot_id = request.match_info.get("snapshot_id", "").strip()
    try:
        payload = _get_tool_access_service(request).snapshots.delete_snapshot(snapshot_id)
    except KeyError:
        return _error_json(404, "Snapshot not found")
    except RuntimeError as exc:
        return _error_json(503, str(exc))
    return web.json_response({"ok": True, "deleted": snapshot_id, "snapshot": payload})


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
            "label": "AI Default Workspace",
            "description": "Primary working directory shared by assistant and skills (most commonly used)",
            "path": str(ws),
        },
        {
            "id": "media",
            "source": "builtin",
            "label": "Chat and Upload Cache",
            "description": "Media cache for files and images uploaded in conversations",
            "path": str(get_media_dir().resolve()),
        },
        {
            "id": "data",
            "source": "builtin",
            "label": "Program Data Directory",
            "description": "Local data and configuration storage used by Uniflo",
            "path": str(get_data_dir().resolve()),
        },
        {
            "id": "home",
            "source": "builtin",
            "label": "My Home Folder",
            "description": "Home directory of the current user (Desktop, Documents, and other common locations)",
            "path": str(Path.home().resolve()),
        },
    ]
    extras_res = _get_extra_roots_resolved()
    for spec in _parse_uniflo_web_extra_roots():
        rid = spec["id"]
        p = extras_res.get(rid)
        roots.append(
            {
                "id": rid,
                "source": "extra",
                "label": spec["label"],
                "description": "Mount point configured via UNIFLO_WEB_EXTRA_ROOTS (for example cloud-sync directories)",
                "path": str(p) if p else spec["path"],
                "available": p is not None,
            }
        )
    custom_res = _resolve_custom_roots(request)
    for spec in _read_custom_roots(request):
        rid = spec["id"]
        p = custom_res.get(rid)
        roots.append(
            {
                "id": rid,
                "source": "custom",
                "label": spec["label"],
                "description": "Asset root added in the frontend; used as task context base path and relative-path anchor, not as an access boundary",
                "path": str(p) if p else spec["path"],
                "available": p is not None,
            }
        )
    return web.json_response({"roots": roots})


async def handle_create_workspace_root(request: web.Request) -> web.Response:
    """POST /api/workspace/roots — add a user-defined storage root."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    raw_path = body.get("path")
    if not isinstance(raw_path, str) or not raw_path.strip():
        return _error_json(400, "Field 'path' must be a non-empty string")
    try:
        resolved = Path(raw_path).expanduser().resolve()
    except OSError as e:
        return _error_json(400, f"Invalid path: {e}")
    if not resolved.is_dir():
        return _error_json(400, "Field 'path' must point to an existing directory")

    label = str(body.get("label") or resolved.name or "Asset Root").strip()
    requested_id = _normalize_root_id(body.get("id"))
    reserved = {"workspace", "media", "data", "home"}
    existing = _read_custom_roots(request)
    for item in existing:
        try:
            if Path(item["path"]).expanduser().resolve() == resolved:
                item["label"] = label or item["label"]
                _write_custom_roots(request, existing)
                return web.json_response(
                    {
                        "root": {
                            "id": item["id"],
                            "source": "custom",
                            "label": item["label"],
                            "description": "Asset root added in the frontend; used as task context base path and relative-path anchor, not as an access boundary",
                            "path": str(resolved),
                            "available": True,
                        }
                    }
                )
        except OSError:
            continue

    if requested_id and requested_id not in reserved and not any(item["id"] == requested_id for item in existing):
        rid = requested_id
    else:
        rid = _new_custom_root_id(request, label, resolved)
    root = {"id": rid, "label": label or rid, "path": str(resolved)}
    existing.append(root)
    _write_custom_roots(request, existing)
    return web.json_response(
        {
            "root": {
                **root,
                "source": "custom",
                "description": "Asset root added in the frontend; used as task context base path and relative-path anchor, not as an access boundary",
                "available": True,
            }
        }
    )


async def handle_delete_workspace_root(request: web.Request) -> web.Response:
    """DELETE /api/workspace/roots/{root_id} — remove a user-defined storage root."""
    root_id = request.match_info.get("root_id", "").strip()
    if not root_id:
        return _error_json(400, "root_id is required")
    if root_id in {"workspace", "media", "data", "home"}:
        return _error_json(403, f"Cannot delete built-in root: {root_id}")
    roots = _read_custom_roots(request)
    filtered = [r for r in roots if r["id"] != root_id]
    if len(filtered) == len(roots):
        return _error_json(404, f"Custom root not found: {root_id}")
    _write_custom_roots(request, filtered)
    return web.json_response({"ok": True, "deleted": root_id})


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
        for child in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            if len(entries) >= max_entries:
                break
            name = child.name
            if name.startswith("."):
                continue
            try:
                st = child.stat()
                is_dir = child.is_dir()
                entries.append(
                    {
                        "name": name,
                        "type": "dir" if is_dir else "file",
                        "size": None if is_dir else st.st_size,
                        "mtime": int(st.st_mtime),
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
    """GET /api/workspace/search?q=&root=&scope=&style=&semantic=

    * ``semantic=true``: scandir coarse filter → optional ``semantic_quick=1`` (no LLM) →
      else read 512B previews (top 30 shallow paths) → LLM JSON rank. Full path needs
      ``agent_loop`` + provider; quick path does not.
    * ``semantic=false``: bounded substring/glob scan via ``workspace_search_matches``.
    """
    root_id = request.query.get("root", "workspace")
    if not isinstance(root_id, str):
        root_id = "workspace"
    try:
        root = _resolve_browser_root(request, root_id)
    except ValueError as exc:
        return _error_json(400, str(exc))

    q_raw = request.query.get("q", "")
    if not isinstance(q_raw, str):
        q_raw = ""
    q = q_raw.strip()
    if not q:
        return web.json_response({"data": [], "truncated": False, "scanned": 0, "root": root_id})

    scope_raw = request.query.get("scope", "file")
    if not isinstance(scope_raw, str):
        scope_raw = "file"
    style_raw = request.query.get("style", "auto")
    if not isinstance(style_raw, str):
        style_raw = "auto"
    scope_clean = scope_raw.strip().lower()
    if scope_clean not in ("file", "path"):
        scope_clean = "file"
    style_clean = style_raw.strip().lower()
    if style_clean not in ("auto", "substring", "glob"):
        style_clean = "auto"

    sem_raw = request.query.get("semantic")
    semantic = isinstance(sem_raw, str) and sem_raw.strip().lower() in ("1", "true", "yes", "on")

    root_path = root.resolve()

    if semantic:
        semantic_quick = _query_flag(request.query.get("semantic_quick"))
        include_large = _query_flag(request.query.get("include_large"))
        common_dirs_only = _query_flag(request.query.get("common_dirs_only"))
        exts_raw = request.query.get("exts")
        exts_allowed = parse_semantic_exts_query(exts_raw if isinstance(exts_raw, str) else None)
        rerank_model_raw = request.query.get("rerank_model")
        rerank_model_override = (
            rerank_model_raw.strip()
            if isinstance(rerank_model_raw, str) and rerank_model_raw.strip()
            else None
        )
        literal_coarse = _query_flag(request.query.get("semantic_literal"))

        agent_loop = request.app.get("agent_loop")
        provider = getattr(agent_loop, "provider", None) if agent_loop else None
        model = getattr(agent_loop, "model", None) if agent_loop else None

        if not semantic_quick and provider is None:
            return _error_json(
                503,
                "Semantic search requires a configured large model (check API key and provider), or disable semantic search and retry.",
            )

        collect_q = q
        expansion_terms: list[str] = []
        expansion_warn: str | None = None
        expand_to_s, rerank_to_s = _semantic_search_llm_timeouts()
        if provider is not None and not literal_coarse:
            model_for_expand = rerank_model_override or model or str(request.app.get("model_name") or "")
            collect_q, expansion_terms, expansion_warn = await expand_workspace_search_coarse_query(
                provider,
                model_for_expand or None,
                q,
                timeout_s=expand_to_s,
            )

        candidates, files_scanned, cand_truncated = collect_candidates(
            root_path,
            collect_q,
            max_candidates=_SEMANTIC_MAX_CANDIDATES,
            include_large=include_large,
            common_dirs_only=common_dirs_only,
            allowed_suffixes=exts_allowed,
            mtime_fallback=True,
        )
        empty_semantic: dict[str, Any] = {
            "data": [],
            "truncated": cand_truncated,
            "scanned": files_scanned,
            "root": root_id,
            "scope": scope_clean,
            "style": style_clean,
            "semantic": True,
            "ranked_by_ai": False,
            "candidate_count": 0,
            "rank_pending": False,
        }
        if expansion_terms:
            empty_semantic["semantic_expansion"] = expansion_terms
        if expansion_warn:
            empty_semantic["semantic_expansion_warning"] = expansion_warn
        if not candidates:
            return web.json_response(empty_semantic)

        if semantic_quick:
            data = stable_fallback_items(candidates, top_k=min(200, len(candidates)))
            can_rank = provider is not None
            quick_body: dict[str, Any] = {
                "data": data,
                "candidates": candidates,
                "truncated": cand_truncated,
                "scanned": files_scanned,
                "root": root_id,
                "scope": scope_clean,
                "style": style_clean,
                "semantic": True,
                "ranked_by_ai": False,
                "candidate_count": len(candidates),
                "rank_pending": can_rank and len(candidates) > 0,
            }
            if not can_rank:
                quick_body["semantic_warning"] = "no_llm"
            if expansion_terms:
                quick_body["semantic_expansion"] = expansion_terms
            if expansion_warn:
                quick_body["semantic_expansion_warning"] = expansion_warn
            return web.json_response(quick_body)

        rank_pool = select_rank_pool(candidates, q, limit=30)
        enriched = await attach_previews_to_candidates(rank_pool)
        model_for_rank = rerank_model_override or model or str(request.app.get("model_name") or "")
        rer = await rerank_candidates_by_llm(
            provider,
            model_for_rank or None,
            q,
            enriched,
            top_k=20,
            timeout_s=rerank_to_s,
        )
        ranked_by_ai = False
        semantic_warning: str | None = None
        rer_items = rer.get("items") or []
        if rer_items:
            data = rer_items
            ranked_by_ai = any(
                isinstance(row, dict) and row.get("relevance_score") is not None for row in rer_items
            )
            semantic_warning = rer.get("warning")
        else:
            h = heuristic_rank_candidates(q, enriched or rank_pool, top_k=20)
            if h:
                data = h
                ranked_by_ai = True
                semantic_warning = rer.get("warning")
            else:
                data = stable_fallback_items(candidates, top_k=min(200, len(candidates)))
                semantic_warning = rer.get("warning") or "fallback"
        body: dict[str, Any] = {
            "data": data,
            "truncated": cand_truncated,
            "scanned": files_scanned,
            "root": root_id,
            "scope": scope_clean,
            "style": style_clean,
            "semantic": True,
            "ranked_by_ai": ranked_by_ai,
            "candidate_count": len(candidates),
            "rank_pending": False,
        }
        if semantic_warning:
            body["semantic_warning"] = semantic_warning
        if expansion_terms:
            body["semantic_expansion"] = expansion_terms
        if expansion_warn:
            body["semantic_expansion_warning"] = expansion_warn
        return web.json_response(body)

    matches: list[dict[str, Any]] = []
    max_matches = 200
    scanned = 0
    try:
        for dirpath, _dirnames, filenames in os.walk(root_path, topdown=True, followlinks=False):
            for fn in filenames:
                scanned += 1
                if len(matches) >= max_matches:
                    break
                fp = Path(dirpath) / fn
                try:
                    rel = fp.relative_to(root_path)
                    rel_posix = str(rel).replace("\\", "/")
                    if not workspace_search_matches(
                        q, fn, rel_posix, scope=scope_clean, style=style_clean
                    ):
                        continue
                    st = fp.stat()
                    matches.append(
                        {
                            "path": rel_posix,
                            "name": fn,
                            "size": st.st_size,
                            "mtime": int(st.st_mtime),
                        }
                    )
                except (OSError, ValueError):
                    continue
            if len(matches) >= max_matches:
                break
    except OSError as exc:
        return _error_json(500, str(exc))

    truncated = len(matches) >= max_matches
    return web.json_response(
        {
            "data": matches,
            "truncated": truncated,
            "scanned": scanned,
            "root": root_id,
            "scope": scope_clean,
            "style": style_clean,
            "semantic": False,
        }
    )


async def handle_workspace_semantic_rank(request: web.Request) -> web.Response:
    """POST /api/workspace/search/semantic-rank — LLM rerank for candidates from semantic quick."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    root_id = body.get("root", "workspace")
    if not isinstance(root_id, str):
        root_id = "workspace"
    try:
        root = _resolve_browser_root(request, root_id)
    except ValueError as exc:
        return _error_json(400, str(exc))
    root_path = root.resolve()
    q_raw = body.get("q", "")
    if not isinstance(q_raw, str):
        q_raw = ""
    q = q_raw.strip()
    if not q:
        return _error_json(400, "q is required")
    raw_cands = body.get("candidates")
    if not isinstance(raw_cands, list) or not raw_cands:
        return _error_json(400, "candidates must be a non-empty list")
    if len(raw_cands) > _SEMANTIC_MAX_CANDIDATES:
        return _error_json(400, f"candidates length must be at most {_SEMANTIC_MAX_CANDIDATES}")

    normalized: list[dict[str, Any]] = []
    for i, row in enumerate(raw_cands):
        if not isinstance(row, dict):
            return _error_json(400, f"candidates[{i}] must be an object")
        abs_path = row.get("abs_path")
        rel_posix = row.get("rel_posix")
        name = row.get("name")
        if not isinstance(abs_path, str) or not isinstance(rel_posix, str) or not isinstance(name, str):
            return _error_json(400, f"candidates[{i}] needs abs_path, rel_posix, name as strings")
        if not abs_path.strip() or not name.strip():
            return _error_json(400, f"candidates[{i}] has empty path or name")
        if not _workspace_abs_path_under_root(abs_path, root_path):
            return _error_json(403, "candidate path escapes root")
        try:
            size = int(row.get("size", 0))
            mtime = int(row.get("mtime", 0))
        except (TypeError, ValueError):
            return _error_json(400, f"candidates[{i}] has invalid size/mtime")
        normalized.append(
            {
                "abs_path": abs_path,
                "rel_posix": rel_posix.replace("\\", "/"),
                "name": name,
                "size": size,
                "mtime": mtime,
            }
        )

    agent_loop = request.app.get("agent_loop")
    provider = getattr(agent_loop, "provider", None) if agent_loop else None
    model = getattr(agent_loop, "model", None) if agent_loop else None
    if provider is None:
        return _error_json(
            503,
            "Semantic ranking requires a configured large model (check API key and provider).",
        )
    rm = body.get("rerank_model")
    rerank_model_override = rm.strip() if isinstance(rm, str) and rm.strip() else None
    _, rerank_to_s = _semantic_search_llm_timeouts()

    rank_pool = select_rank_pool(normalized, q, limit=30)
    enriched = await attach_previews_to_candidates(rank_pool)
    model_for_rank = rerank_model_override or model or str(request.app.get("model_name") or "")
    rer = await rerank_candidates_by_llm(
        provider,
        model_for_rank or None,
        q,
        enriched,
        top_k=20,
        timeout_s=rerank_to_s,
    )
    ranked_by_ai = False
    semantic_warning: str | None = None
    rer_items = rer.get("items") or []
    if rer_items:
        data = rer_items
        ranked_by_ai = any(
            isinstance(row, dict) and row.get("relevance_score") is not None for row in rer_items
        )
        semantic_warning = rer.get("warning")
    else:
        h = heuristic_rank_candidates(q, enriched or rank_pool, top_k=20)
        if h:
            data = h
            ranked_by_ai = True
            semantic_warning = rer.get("warning")
        else:
            data = stable_fallback_items(normalized, top_k=min(200, len(normalized)))
            semantic_warning = rer.get("warning") or "fallback"
    out_body: dict[str, Any] = {
        "data": data,
        "truncated": False,
        "scanned": 0,
        "root": root_id,
        "semantic": True,
        "ranked_by_ai": ranked_by_ai,
        "candidate_count": len(normalized),
        "rank_pending": False,
    }
    if semantic_warning:
        out_body["semantic_warning"] = semantic_warning
    return web.json_response(out_body)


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
            for fn in filenames:
                if file_count >= max_files:
                    truncated = True
                    break
                fp = Path(dirpath) / fn
                try:
                    if fp.is_file():
                        workspace_bytes += fp.stat().st_size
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


def _resolve_library_source_root(request: web.Request, root_id: str | None) -> Path:
    """Allow Library imports from workspace, home, and configured extra roots only."""
    rid = (root_id or "workspace").strip()
    rid_lower = rid.lower()
    if rid_lower in {"workspace", "home"}:
        return _resolve_browser_root(request, rid_lower)
    extras = _get_extra_roots_resolved()
    if rid in extras:
        return extras[rid]
    if rid_lower in {"media", "data"}:
        raise ValueError(f"Library import does not allow root id: {rid!r}")
    raise ValueError(f"Unknown root id: {rid!r}")


def _coerce_library_tags(value: Any) -> list[str] | str | None:
    if value is None:
        return None
    if isinstance(value, list):
        return [str(item) for item in value]
    return str(value)


async def handle_library_import(request: web.Request) -> web.Response:
    """POST /api/library/import."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body

    root_id = body.get("root")
    rel_path = body.get("path")
    if not isinstance(root_id, str) or not root_id.strip():
        return _error_json(400, "Field 'root' must be a non-empty string")
    if not isinstance(rel_path, str) or not rel_path.strip():
        return _error_json(400, "Field 'path' must be a non-empty string")

    try:
        base = _resolve_library_source_root(request, root_id)
        source_path = _safe_subpath(base, rel_path)
    except ValueError as exc:
        return _error_json(400, str(exc))

    if not source_path.exists():
        return _error_json(404, "Path not found")
    if not source_path.is_file():
        return _error_json(400, "Only files can be imported into the library")

    try:
        data = source_path.read_bytes()
    except OSError as exc:
        return _error_json(500, str(exc), err_type="server_error")

    source_value = body.get("source")
    if isinstance(source_value, str) and source_value.strip():
        source = source_value.strip()
    else:
        source = f"{root_id}:{Path(rel_path).as_posix()}"

    try:
        record = _library_service(request).ingest_bytes(
            filename=source_path.name,
            data=data,
            tags=_coerce_library_tags(body.get("tags")),
            category=body.get("category") if isinstance(body.get("category"), str) else None,
            source=source,
            notes=body.get("notes") if isinstance(body.get("notes"), str) else None,
            display_name=(
                body.get("display_name")
                if isinstance(body.get("display_name"), str)
                else None
            ),
        )
    except ValueError as exc:
        return _error_json(400, str(exc))

    payload = record.to_dict()
    payload["imported_from"] = {
        "root": root_id,
        "path": Path(rel_path).as_posix(),
        "absolute_path": str(source_path),
    }
    return web.json_response(payload, status=201)


async def handle_desktop_organize_status(request: web.Request) -> web.Response:
    return web.json_response(_desktop_organize_service(request).status())


async def handle_desktop_organize_plan(request: web.Request) -> web.Response | web.StreamResponse:
    """POST /api/desktop-organize/plan — JSON plan, or SSE when Accept has text/event-stream or query stream=1."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    rules = body.get("rules") if isinstance(body.get("rules"), dict) else {}
    normalized = {str(key): bool(value) for key, value in rules.items()}
    accept = (request.headers.get("Accept") or "").lower()
    stream_q = (request.rel_url.query.get("stream") or "").strip().lower()
    wants_stream = "text/event-stream" in accept or stream_q in ("1", "true", "yes", "sse")

    if wants_stream:
        svc = _desktop_organize_service(request)
        resp = web.StreamResponse()
        resp.content_type = "text/event-stream"
        resp.headers["Cache-Control"] = "no-cache"
        resp.headers["Connection"] = "keep-alive"
        resp.headers["Pragma"] = "no-cache"
        resp.headers["X-Accel-Buffering"] = "no"
        await resp.prepare(request)

        async def write_event(obj: dict[str, Any]) -> None:
            line = _json.dumps(obj, ensure_ascii=False)
            await resp.write(f"data: {line}\n\n".encode("utf-8"))

        async def on_progress(msg: str) -> None:
            if msg.strip():
                await write_event({"type": "progress", "text": msg.strip()})

        async def on_delta(chunk: str) -> None:
            if chunk:
                await write_event({"type": "delta", "text": chunk})

        async def on_thinking(chunk: str) -> None:
            if chunk:
                await write_event({"type": "thinking", "text": chunk})

        try:
            await write_event({"type": "progress", "text": "已接入，开始生成桌面整理计划…"})
            plan = await svc.build_plan(
                normalized,
                on_progress=on_progress,
                on_llm_delta=on_delta,
                on_llm_thinking=on_thinking,
            )
            await write_event({"type": "done", "plan": plan.to_dict()})
        except ValueError as exc:
            await write_event({"type": "error", "message": str(exc), "code": "bad_request"})
        except RuntimeError as exc:
            await write_event({"type": "error", "message": str(exc), "code": "unavailable"})
        except Exception as exc:  # noqa: BLE001
            logger.exception("desktop organize plan SSE failed")
            await write_event({"type": "error", "message": str(exc), "code": "server_error"})
        finally:
            try:
                await resp.write(b"data: [DONE]\n\n")
            except (ConnectionResetError, BrokenPipeError, asyncio.CancelledError):
                pass
        return resp

    try:
        plan = await _desktop_organize_service(request).build_plan(normalized)
    except ValueError as exc:
        return _error_json(400, str(exc))
    except RuntimeError as exc:
        return _error_json(503, str(exc), err_type="server_error")
    except Exception as exc:
        return _error_json(500, str(exc), err_type="server_error")
    return web.json_response(plan.to_dict(), status=201)


async def handle_desktop_organize_apply(request: web.Request) -> web.Response:
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    plan_id = body.get("plan_id")
    if not isinstance(plan_id, str) or not plan_id.strip():
        return _error_json(400, "Field 'plan_id' must be a non-empty string")
    try:
        result = _desktop_organize_service(request).apply_plan(plan_id.strip())
    except KeyError:
        return _error_json(404, f"Desktop organize plan not found: {plan_id}")
    except (FileNotFoundError, FileExistsError, ValueError) as exc:
        return _error_json(409, str(exc))
    except Exception as exc:
        return _error_json(500, str(exc), err_type="server_error")
    return web.json_response(result)


async def handle_desktop_organize_snapshots(request: web.Request) -> web.Response:
    data = _desktop_organize_service(request).list_snapshots()
    return web.json_response({"data": data, "total": len(data)})


async def handle_desktop_organize_snapshot(request: web.Request) -> web.Response:
    snapshot_id = request.match_info["snapshot_id"]
    try:
        payload = _desktop_organize_service(request).get_snapshot(snapshot_id)
    except KeyError:
        return _error_json(404, f"Desktop organize snapshot not found: {snapshot_id}")
    return web.json_response(payload)


async def handle_desktop_organize_restore(request: web.Request) -> web.Response:
    snapshot_id = request.match_info["snapshot_id"]
    try:
        payload = _desktop_organize_service(request).restore_snapshot(snapshot_id)
    except KeyError:
        return _error_json(404, f"Desktop organize snapshot not found: {snapshot_id}")
    except RestoreConflictError as exc:
        return web.json_response(
            {
                "error": {
                    "message": "Desktop snapshot restore has conflicts",
                    "type": "conflict_error",
                    "code": 409,
                    "conflicts": exc.conflicts,
                }
            },
            status=409,
        )
    except ValueError as exc:
        return _error_json(400, str(exc))
    return web.json_response(payload)


async def handle_desktop_organize_delete_snapshot(request: web.Request) -> web.Response:
    snapshot_id = request.match_info["snapshot_id"]
    try:
        payload = _desktop_organize_service(request).delete_snapshot(snapshot_id)
    except KeyError:
        return _error_json(404, f"Desktop organize snapshot not found: {snapshot_id}")
    return web.json_response(payload)


async def handle_chat_completions_get(request: web.Request) -> web.Response:
    """GET /v1/chat/completions — browsers default to GET; return JSON instead of a bare 405 page."""
    return web.json_response(
        {
            "error": {
                "message": (
                    "HTTP GET is not supported on /v1/chat/completions. "
                    "Use HTTP POST with Content-Type: application/json (OpenAI chat completions format: "
                    "model, messages, optional stream/session_id)."
                ),
                "type": "invalid_request_error",
                "code": 405,
            }
        },
        status=405,
        headers={"Allow": "POST, OPTIONS"},
    )


async def handle_chat_completions_options(request: web.Request) -> web.Response:
    """OPTIONS /v1/chat/completions — CORS preflight when the browser calls the API origin directly."""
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


def _asset_service(request: web.Request) -> AssetService:
    return AssetService(_asset_store(request))


def _workspace_service(request: web.Request) -> TaskWorkspaceService:
    return request.app["workspace_service"]


def _workflow_service(request: web.Request) -> WorkflowService:
    return request.app["workflow_service"]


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


async def handle_create_second_level_skill(request: web.Request) -> web.Response:
    """POST /api/second-level-skills — 手动新建二级技能（不依赖 Run）。"""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    name = body.get("name")
    if not isinstance(name, str) or not name.strip():
        return _error_json(400, "Field 'name' must be a non-empty string")
    description = body.get("description")
    content = body.get("content")
    if description is not None and not isinstance(description, str):
        return _error_json(400, "Field 'description' must be a string when provided")
    if content is not None and not isinstance(content, str):
        return _error_json(400, "Field 'content' must be a string when provided")
    try:
        metadata = _second_level_service(request).create_manual(
            name=name.strip(),
            description=description.strip() if isinstance(description, str) else None,
            content=content if isinstance(content, str) else None,
        )
    except OSError as exc:
        return _error_json(500, str(exc))
    return web.json_response(metadata, status=201)


async def handle_patch_second_level_skill(request: web.Request) -> web.Response:
    """PATCH /api/second-level-skills/{skill_id} — 更新名称、描述或整份 SKILL.md。"""
    skill_id = request.match_info["skill_id"]
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    kw: dict[str, Any] = {"name": _MISSING, "description": _MISSING, "content": _MISSING}
    if "name" in body:
        v = body.get("name")
        if not isinstance(v, str):
            return _error_json(400, "Field 'name' must be a string when provided")
        kw["name"] = v
    if "description" in body:
        v = body.get("description")
        if v is not None and not isinstance(v, str):
            return _error_json(400, "Field 'description' must be a string or null when provided")
        kw["description"] = v
    if "content" in body:
        v = body.get("content")
        if not isinstance(v, str):
            return _error_json(400, "Field 'content' must be a string when provided")
        kw["content"] = v
    if kw["name"] is _MISSING and kw["description"] is _MISSING and kw["content"] is _MISSING:
        return _error_json(400, "Provide at least one of: name, description, content")
    try:
        meta = _second_level_service(request).update(
            skill_id,
            name=kw["name"],
            description=kw["description"],
            content=kw["content"],
        )
    except TypeError as exc:
        return _error_json(400, str(exc))
    except ValueError as exc:
        return _error_json(400, str(exc))
    except KeyError:
        return _error_json(404, f"Second-level Skill not found: {skill_id}")
    return web.json_response(meta)


async def handle_delete_second_level_skill(request: web.Request) -> web.Response:
    """DELETE /api/second-level-skills/{skill_id}."""
    skill_id = request.match_info["skill_id"]
    try:
        _second_level_service(request).delete(skill_id)
    except ValueError as exc:
        return _error_json(400, str(exc))
    except KeyError:
        return _error_json(404, f"Second-level Skill not found: {skill_id}")
    return web.json_response({"ok": True})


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


_ALLOWED_CATALOG_KINDS = frozenset(
    {
        "asset_application",
        "asset_file",
        "skill",
        "workflow_app",
        "second_level_run_skill",
        "mcp_server",
    }
)


async def handle_catalog_schema(_request: web.Request) -> web.Response:
    """GET /api/catalog/schema — static AppItem field contract (no secrets)."""
    from uniflo.catalog.builder import catalog_schema

    return web.json_response({"ok": True, "data": catalog_schema()})


async def handle_catalog_items(request: web.Request) -> web.Response:
    """GET /api/catalog/items — unified AppItem list for management / store UIs.

    Query:
        kinds — comma-separated subset of AppItem.kind (optional)
        limit — max rows (default 500, cap 2000)
    """
    from uniflo.catalog.builder import build_catalog

    q = request.rel_url.query
    kinds_param = (q.get("kinds") or "").strip()
    kinds_filter: set[str] | None = None
    if kinds_param:
        kinds_filter = {x.strip() for x in kinds_param.split(",") if x.strip()}
        kinds_filter = {k for k in kinds_filter if k in _ALLOWED_CATALOG_KINDS}
        if not kinds_filter:
            kinds_filter = None
    try:
        limit = int(q.get("limit", "500"))
    except ValueError:
        limit = 500
    limit = max(1, min(limit, 2000))
    workspace = Path(request.app["workspace_root"])
    asset_store: AssetStore = request.app["asset_store"]
    rt = request.app.get("runtime_config")
    rows = build_catalog(
        workspace=workspace,
        asset_store=asset_store,
        runtime_config=rt,
        kinds=kinds_filter,
        limit=limit,
    )
    return web.json_response({"ok": True, "data": rows, "count": len(rows)})


async def handle_market_meta(_request: web.Request) -> web.Response:
    """GET /api/market/meta — 各来源 data_mode（live / mock）与持久化边界说明。"""
    from uniflo.market.service import get_market_meta

    return web.json_response({"ok": True, "data": get_market_meta()})


async def handle_market_items(request: web.Request) -> web.Response:
    """GET /api/market/items — 聚合市场行；q 搜索；source=uniflo|clawhub|skillmp 筛选。"""
    from uniflo.config.env_bootstrap import load_uniflo_dotenv
    from uniflo.market.clawhub_client import clawhub_live_enabled, fetch_clawhub_market_rows
    from uniflo.market.installed_store import InstalledStore
    from uniflo.market.service import list_market_items
    from uniflo.market.skillmp_client import (
        _skillmp_meta_from_payload,
        fetch_skillmp_market_rows,
        resolve_skillmp_api_key,
    )

    load_uniflo_dotenv()
    q = request.rel_url.query.get("q")
    source = request.rel_url.query.get("source")
    skillmp_search = (request.rel_url.query.get("skillmp_search") or "keyword").strip().lower()
    if skillmp_search not in ("keyword", "ai"):
        skillmp_search = "keyword"
    skillmp_sort = (request.rel_url.query.get("skillmp_sort") or request.rel_url.query.get("sort") or "").strip()
    skillmp_append_only = (request.rel_url.query.get("skillmp_append_only") or "").strip() == "1"
    raw_page = request.rel_url.query.get("skillmp_page") or "1"
    try:
        skillmp_page = max(1, min(int(str(raw_page).strip()), 100_000))
    except ValueError:
        skillmp_page = 1
    clawhub_cursor_raw = request.rel_url.query.get("clawhub_cursor")
    clawhub_cursor = (clawhub_cursor_raw or "").strip() or None
    clawhub_search = (request.rel_url.query.get("clawhub_search") or "keyword").strip().lower()
    if clawhub_search not in ("keyword", "ai"):
        clawhub_search = "keyword"
    clawhub_sort = (request.rel_url.query.get("clawhub_sort") or "stars").strip()
    workspace = Path(request.app["workspace_root"])
    asset_store: AssetStore = request.app["asset_store"]
    rt = request.app.get("runtime_config")
    store = InstalledStore(workspace / "market" / "installed.json")

    src_l = (source or "").strip().lower()
    skill_key = resolve_skillmp_api_key()
    skillmp_live: list[dict] | None = None
    skillmp_use_live = False
    skillmp_meta_out: dict[str, Any] = {}
    clawhub_live: list[dict] | None = None
    clawhub_use_live = False
    clawhub_meta_out: dict[str, Any] = {}
    warnings: list[str] = []

    if skillmp_append_only:
        if src_l != "skillmp":
            return _error_json(400, "skillmp_append_only 仅可与 source=skillmp 连用")
        if not skill_key:
            return _error_json(400, "需要 UNIFLO_SKILLMP_API_KEY 才能加载更多 SkillsMP 结果")
        rows_live, err, skillmp_notes, skillmp_meta_out = await fetch_skillmp_market_rows(
            skill_key,
            q if isinstance(q, str) else None,
            mode=skillmp_search,
            installed=store,
            limit=40,
            keyword_sort_by=skillmp_sort if skillmp_search == "keyword" else None,
            page=skillmp_page,
        )
        if err:
            warnings.append(err)
        for note in skillmp_notes:
            if note:
                warnings.append(note)
        payload: dict[str, Any] = {
            "ok": True,
            "data": rows_live or [],
            "count": len(rows_live or []),
            "skillmp_meta": skillmp_meta_out,
            "append_only": True,
        }
        if warnings:
            payload["warnings"] = warnings
        return web.json_response(payload)

    want_clawhub = clawhub_live_enabled() and (not src_l or src_l == "clawhub" or src_l == "")
    want_skillmp = skill_key and (not src_l or src_l == "skillmp" or src_l == "")

    if want_clawhub and want_skillmp:
        ch_coro = fetch_clawhub_market_rows(
            q if isinstance(q, str) else None,
            store,
            limit=48,
            cursor=clawhub_cursor,
            browse_sort=clawhub_sort,
            search_mode=clawhub_search,
        )
        sm_coro = fetch_skillmp_market_rows(
            skill_key,
            q if isinstance(q, str) else None,
            mode=skillmp_search,
            installed=store,
            limit=40,
            keyword_sort_by=skillmp_sort if skillmp_search == "keyword" else None,
            page=skillmp_page,
        )
        ch_out, sm_out = await asyncio.gather(ch_coro, sm_coro)
        ch_rows, ch_err, ch_warn, ch_meta = ch_out
        clawhub_meta_out = ch_meta
        if ch_err:
            warnings.append(ch_err)
        else:
            clawhub_live = ch_rows
            clawhub_use_live = True
            for w in ch_warn:
                if w:
                    warnings.append(w)
        rows_live, err, skillmp_notes, skillmp_meta_out = sm_out
        if err:
            warnings.append(err)
        else:
            skillmp_live = rows_live
            skillmp_use_live = True
            for note in skillmp_notes:
                if note:
                    warnings.append(note)
    elif want_clawhub:
        ch_rows, ch_err, ch_warn, ch_meta = await fetch_clawhub_market_rows(
            q if isinstance(q, str) else None,
            store,
            limit=48,
            cursor=clawhub_cursor,
            browse_sort=clawhub_sort,
            search_mode=clawhub_search,
        )
        clawhub_meta_out = ch_meta
        if ch_err:
            warnings.append(ch_err)
        else:
            clawhub_live = ch_rows
            clawhub_use_live = True
            for w in ch_warn:
                if w:
                    warnings.append(w)
    elif want_skillmp:
        rows_live, err, skillmp_notes, skillmp_meta_out = await fetch_skillmp_market_rows(
            skill_key,
            q if isinstance(q, str) else None,
            mode=skillmp_search,
            installed=store,
            limit=40,
            keyword_sort_by=skillmp_sort if skillmp_search == "keyword" else None,
            page=skillmp_page,
        )
        if err:
            warnings.append(err)
        else:
            skillmp_live = rows_live
            skillmp_use_live = True
            for note in skillmp_notes:
                if note:
                    warnings.append(note)

    rows = list_market_items(
        workspace,
        asset_store,
        rt,
        q=q if isinstance(q, str) else None,
        source=source,
        skillmp_live_rows=skillmp_live,
        skillmp_use_live=skillmp_use_live,
        clawhub_live_rows=clawhub_live,
        clawhub_use_live=clawhub_use_live,
    )
    payload = {"ok": True, "data": rows, "count": len(rows)}
    if want_skillmp and skillmp_search == "keyword" and not skillmp_meta_out:
        skillmp_meta_out = _skillmp_meta_from_payload(
            None,
            mode_eff="keyword",
            page_n=skillmp_page,
            lim=40,
            skills_count=0,
        )
    if skillmp_meta_out:
        payload["skillmp_meta"] = skillmp_meta_out
    if want_clawhub and clawhub_meta_out:
        payload["clawhub_meta"] = clawhub_meta_out
    if warnings:
        payload["warnings"] = warnings
    return web.json_response(payload)


async def handle_market_install(request: web.Request) -> web.Response:
    """POST /api/market/install — clawhub 支持 mock / 自定义 / 实时 slug；skillmp 规则见代码。"""
    from uniflo.market.service import market_install

    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    source = body.get("source")
    item_id = body.get("item_id")
    if not isinstance(source, str) or not isinstance(item_id, str):
        return _error_json(400, "Fields 'source' and 'item_id' must be strings")
    workspace = Path(request.app["workspace_root"])
    ok, err = market_install(workspace, source, item_id)
    if not ok:
        return _error_json(400, err or "install failed")
    return web.json_response({"ok": True})


async def handle_market_uninstall(request: web.Request) -> web.Response:
    """POST /api/market/uninstall — 移除 mock 安装记录。"""
    from uniflo.market.service import market_uninstall

    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    source = body.get("source")
    item_id = body.get("item_id")
    if not isinstance(source, str) or not isinstance(item_id, str):
        return _error_json(400, "Fields 'source' and 'item_id' must be strings")
    workspace = Path(request.app["workspace_root"])
    ok, err = market_uninstall(workspace, source, item_id)
    if not ok:
        return _error_json(400, err or "uninstall failed")
    return web.json_response({"ok": True})


async def handle_market_user_items_create(request: web.Request) -> web.Response:
    """POST /api/market/user-items — Clawhub / SkillMp 自定义条目（写入 market/user_market_items.json）。"""
    from uniflo.market.user_items import create_user_item

    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    source = body.get("source")
    if source not in ("clawhub", "skillmp"):
        return _error_json(400, "Field 'source' must be 'clawhub' or 'skillmp'")
    name = body.get("name")
    if not isinstance(name, str) or not name.strip():
        return _error_json(400, "Field 'name' must be a non-empty string")
    description = body.get("description")
    if description is not None and not isinstance(description, str):
        return _error_json(400, "Field 'description' must be a string when provided")
    item_id = body.get("item_id")
    if item_id is not None and not isinstance(item_id, str):
        return _error_json(400, "Field 'item_id' must be a string when provided")
    workspace = Path(request.app["workspace_root"])
    entry, err = create_user_item(
        workspace,
        source,
        name=name,
        description=description if isinstance(description, str) else "",
        item_id=item_id if isinstance(item_id, str) else None,
    )
    if entry is None:
        return _error_json(400, err or "create failed")
    return web.json_response({"ok": True, "data": entry}, status=201)


async def handle_market_user_items_patch(request: web.Request) -> web.Response:
    """PATCH /api/market/user-items — 更新自定义条目的名称或描述。"""
    from uniflo.market.user_items import update_user_item

    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    source = body.get("source")
    if source not in ("clawhub", "skillmp"):
        return _error_json(400, "Field 'source' must be 'clawhub' or 'skillmp'")
    item_id = body.get("item_id")
    if not isinstance(item_id, str) or not item_id.strip():
        return _error_json(400, "Field 'item_id' must be a non-empty string")
    if "name" not in body and "description" not in body:
        return _error_json(400, "Provide at least one of: name, description")
    name: str | None = None
    description: str | None = None
    if "name" in body:
        v = body.get("name")
        if not isinstance(v, str):
            return _error_json(400, "Field 'name' must be a string when provided")
        name = v
    if "description" in body:
        v = body.get("description")
        if v is not None and not isinstance(v, str):
            return _error_json(400, "Field 'description' must be a string or null when provided")
        description = v if isinstance(v, str) else ""
    workspace = Path(request.app["workspace_root"])
    entry, err = update_user_item(
        workspace,
        source,
        item_id.strip(),
        name=name,
        description=description,
    )
    if entry is None:
        return _error_json(400, err or "update failed")
    return web.json_response({"ok": True, "data": entry})


async def handle_market_user_items_delete(request: web.Request) -> web.Response:
    """DELETE /api/market/user-items — 删除自定义条目并移除安装记录（若有）。"""
    from uniflo.market.installed_store import InstalledStore
    from uniflo.market.user_items import delete_user_item

    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    source = body.get("source")
    if source not in ("clawhub", "skillmp"):
        return _error_json(400, "Field 'source' must be 'clawhub' or 'skillmp'")
    item_id = body.get("item_id")
    if not isinstance(item_id, str) or not item_id.strip():
        return _error_json(400, "Field 'item_id' must be a non-empty string")
    workspace = Path(request.app["workspace_root"])
    iid = item_id.strip()
    ok_del, err = delete_user_item(workspace, source, iid)
    if not ok_del:
        return _error_json(400, err or "delete failed")
    InstalledStore(workspace / "market" / "installed.json").remove(source, iid)
    return web.json_response({"ok": True})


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

    has_explicit_title = isinstance(title, str) and bool(title.strip())
    initial_title = title.strip() if has_explicit_title else goal[:80].strip()
    svc = _workspace_service(request)
    record = svc.create(
        title=initial_title,
        goal=goal,
        user_input=user_input or goal,
        status=status,
        session_key=body.get("session_key") if isinstance(body.get("session_key"), str) else None,
    )
    svc.bootstrap_workspace(record.id, user_input or goal)
    record = svc.get(record.id) or record
    if not has_explicit_title:
        transcript = _workspace_title_transcript_for_llm(record)
        if len(transcript.strip()) >= 8:
            try:
                provider = request.app["agent_loop"].provider
                suggested = await svc.suggest_task_workspace_title_llm(transcript, provider)
                if suggested:
                    record = svc.update_fields(record.id, title=suggested, undo_label="AI 生成任务名称")
            except Exception as exc:
                logger.warning("workspace create LLM title skipped: {}", exc)
    return web.json_response(record.to_dict(), status=201)


async def handle_list_workspaces(request: web.Request) -> web.Response:
    """GET /api/workspaces."""
    return web.json_response({"data": [record.to_dict() for record in _workspace_service(request).list()]})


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
    try:
        record = _workspace_service(request).update_fields(
            request.match_info["workspace_id"],
            title=body.get("title"),
            goal=body.get("goal"),
            user_input=body.get("user_input") or body.get("userInput"),
            status=body.get("status"),
            session_key=body.get("session_key") or body.get("sessionKey"),
            metadata=body.get("metadata"),
        )
    except KeyError:
        return _error_json(404, f"Workspace not found: {request.match_info['workspace_id']}")
    return web.json_response(record.to_dict())


async def handle_delete_workspace(request: web.Request) -> web.Response:
    """DELETE /api/workspaces/{workspace_id}."""
    workspace_id = request.match_info["workspace_id"]
    try:
        _workspace_service(request).delete(workspace_id)
    except KeyError:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    return web.Response(status=204)


async def handle_add_workspace_context(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/context."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    workspace_id = request.match_info["workspace_id"]
    kind = body.get("kind")
    ref_id = body.get("ref_id") or body.get("refId")
    if kind not in {"asset", "memory", "run", "library"}:
        return _error_json(400, "Field 'kind' must be one of asset, memory, run, library")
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
            description=body.get("description") if isinstance(body.get("description"), str) else None,
            metadata=metadata if isinstance(metadata, dict) else None,
        )
    except KeyError:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    return web.json_response(record.to_dict())


def _context_status(value: Any, default: str) -> str | None:
    status_value = value or default
    if status_value not in {"recommended", "confirmed", "rejected"}:
        return None
    return str(status_value)


def _filesystem_context_title(rel_path: str, entry_type: str) -> str:
    if not rel_path:
        return "Asset Root"
    name = Path(rel_path).name or rel_path
    return f"{name}/" if entry_type == "directory" else name


async def handle_add_workspace_file_context(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/context/files."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    workspace_id = request.match_info["workspace_id"]
    if _workspace_service(request).get(workspace_id) is None:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    root_id = body.get("root")
    if not isinstance(root_id, str) or not root_id.strip():
        return _error_json(400, "Field 'root' must be a non-empty string")
    raw_paths = body.get("paths")
    if not isinstance(raw_paths, list) or not raw_paths:
        return _error_json(400, "Field 'paths' must be a non-empty array")
    status_value = _context_status(body.get("status"), "confirmed")
    if status_value is None:
        return _error_json(400, "Field 'status' must be recommended, confirmed, or rejected")
    try:
        root = _resolve_browser_root(request, root_id)
    except ValueError as exc:
        return _error_json(400, str(exc))

    created_refs: list[dict[str, Any]] = []
    asset_service = _asset_service(request)
    workspace_service = _workspace_service(request)
    for raw_path in raw_paths:
        if not isinstance(raw_path, str):
            return _error_json(400, "Every item in 'paths' must be a string")
        rel_path = "/".join(part for part in raw_path.replace("\\", "/").split("/") if part)
        try:
            target = _safe_subpath(root, rel_path)
        except ValueError:
            return _error_json(400, f"Path is outside selected root: {raw_path}")
        if not target.exists():
            return _error_json(404, f"Path not found: {raw_path}")
        entry_type = "directory" if target.is_dir() else "file"
        title = _filesystem_context_title(rel_path, entry_type)
        asset = asset_service.create_filesystem_asset(
            title=title,
            description=f"{root_id}:{rel_path or '/'}",
            storage_root=root_id,
            rel_path=rel_path,
            abs_path=str(target),
            entry_type=entry_type,
        )
        record = workspace_service.add_context_ref(
            workspace_id,
            kind="asset",
            ref_id=asset.id,
            status=status_value,
            title=title,
            description=f"{'Folder' if entry_type == 'directory' else 'File'} · {root_id}:{rel_path or '/'}",
            metadata={
                "source": "manual_file_context",
                "asset_type": "file",
                "storage_root": root_id,
                "rel_path": rel_path,
                "abs_path": str(target),
                "entry_type": entry_type,
            },
        )
        refs = [ref.to_dict() for ref in record.context_refs if ref.ref_id == asset.id]
        if refs:
            created_refs.append(refs[-1])
    return web.json_response({"data": created_refs})


async def handle_upload_workspace_context(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/context/uploads."""
    workspace_id = request.match_info["workspace_id"]
    if _workspace_service(request).get(workspace_id) is None:
        return _error_json(404, f"Workspace not found: {workspace_id}")

    media_dir = get_media_dir("api")
    media_root = get_media_dir()
    reader = await request.multipart()
    status_value = "confirmed"
    created_refs: list[dict[str, Any]] = []
    asset_service = _asset_service(request)
    workspace_service = _workspace_service(request)
    saw_file = False
    while True:
        part = await reader.next()
        if part is None:
            break
        if part.name == "status":
            candidate = _context_status((await part.read()).decode("utf-8").strip(), "confirmed")
            if candidate is None:
                return _error_json(400, "Field 'status' must be recommended, confirmed, or rejected")
            status_value = candidate
            continue
        if part.name != "files":
            continue
        saw_file = True
        raw = await part.read()
        if len(raw) > MAX_FILE_SIZE:
            return _error_json(413, f"File '{part.filename}' exceeds {MAX_FILE_SIZE // (1024 * 1024)}MB limit")
        base = safe_filename(part.filename or "upload.bin")
        digest = hashlib.sha256(raw).hexdigest()
        dest = media_dir / digest
        if not dest.exists():
            dest.write_bytes(raw)
        try:
            rel_path = dest.resolve().relative_to(media_root.resolve()).as_posix()
        except ValueError:
            rel_path = f"api/{digest}"
        asset = asset_service.create_filesystem_asset(
            title=base,
            description=f"Uploaded File · {base}",
            storage_root="media",
            rel_path=rel_path,
            abs_path=str(dest.resolve()),
            entry_type="file",
            metadata={"upload_filename": base, "content_sha256": digest},
        )
        record = workspace_service.add_context_ref(
            workspace_id,
            kind="asset",
            ref_id=asset.id,
            status=status_value,
            title=base,
            description=f"Uploaded File · {base}",
            metadata={
                "source": "manual_upload_context",
                "asset_type": "file",
                "storage_root": "media",
                "rel_path": rel_path,
                "abs_path": str(dest.resolve()),
                "entry_type": "file",
                "upload_filename": base,
                "content_sha256": digest,
            },
        )
        refs = [ref.to_dict() for ref in record.context_refs if ref.ref_id == asset.id]
        if refs:
            created_refs.append(refs[-1])
    if not saw_file:
        return _error_json(400, "Multipart field 'files' is required")
    return web.json_response({"data": created_refs})


def _context_id_list(body: dict[str, Any]) -> list[str] | None:
    raw = body.get("context_ref_ids") or body.get("contextRefIds")
    if not isinstance(raw, list):
        return None
    values = [str(item).strip() for item in raw if str(item).strip()]
    return values or None


async def handle_list_recommended_workspace_context(request: web.Request) -> web.Response:
    """GET /api/workspaces/{workspace_id}/context/recommended."""
    try:
        refs = _workspace_service(request).list_context_refs(
            request.match_info["workspace_id"],
            status="recommended",
            enrich=True,
        )
    except KeyError:
        return _error_json(404, f"Workspace not found: {request.match_info['workspace_id']}")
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
    action = request.match_info["action"]
    if action not in {"confirm", "reject"}:
        return _error_json(404, "Unknown context action")
    try:
        record = _workspace_service(request).set_context_status(
            request.match_info["workspace_id"],
            request.match_info["context_ref_id"],
            "confirmed" if action == "confirm" else "rejected",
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


async def handle_delete_workspace_todo(request: web.Request) -> web.Response:
    """DELETE /api/workspaces/{workspace_id}/todos/{todo_id}."""
    try:
        record = _workspace_service(request).delete_todo(
            request.match_info["workspace_id"],
            request.match_info["todo_id"],
        )
    except KeyError:
        return _error_json(404, "Workspace or todo not found")
    return web.json_response(record.to_dict())


async def handle_get_workspace_runs(request: web.Request) -> web.Response:
    """GET /api/workspaces/{workspace_id}/runs."""
    workspace_id = request.match_info["workspace_id"]
    svc = _workspace_service(request)
    if svc.get(workspace_id) is None:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    return web.json_response({"data": [run.to_dict() for run in svc._workspace_runs(workspace_id)]})


async def handle_get_workspace_ledger(request: web.Request) -> web.Response:
    """GET /api/workspaces/{workspace_id}/ledger."""
    try:
        payload = _workspace_service(request).build_execution_ledger(request.match_info["workspace_id"])
    except KeyError:
        return _error_json(404, f"Workspace not found: {request.match_info['workspace_id']}")
    return web.json_response(payload)


async def handle_generate_workspace_plan(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/generate-plan."""
    workspace_id = request.match_info["workspace_id"]
    svc = _workspace_service(request)
    if svc.get(workspace_id) is None:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    try:
        record = await svc.generate_plan(workspace_id, request.app["agent_loop"].provider)
    except (ValueError, KeyError) as exc:
        return _error_json(400, str(exc))
    except Exception as exc:
        return _error_json(500, f"Plan generation failed: {exc}")
    return web.json_response(record.to_dict())


async def handle_confirm_workspace_plan(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/plan/confirm."""
    try:
        record = _workspace_service(request).confirm_execution_plan(request.match_info["workspace_id"])
    except KeyError as exc:
        return _error_json(404, str(exc))
    except ValueError as exc:
        return _error_json(400, str(exc))
    except Exception as exc:
        return _error_json(500, str(exc))
    return web.json_response(record.to_dict())


async def handle_update_plan_step(request: web.Request) -> web.Response:
    """PATCH /api/workspaces/{workspace_id}/plan/steps/{step_id}."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    try:
        record = _workspace_service(request).update_plan_step(
            request.match_info["workspace_id"],
            request.match_info["step_id"],
            body,
        )
    except KeyError as exc:
        return _error_json(404, str(exc))
    except Exception as exc:
        return _error_json(500, str(exc))
    return web.json_response(record.to_dict())


async def handle_append_plan_step(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/plan/steps."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    try:
        record = _workspace_service(request).append_plan_step(request.match_info["workspace_id"], body)
    except ValueError as exc:
        return _error_json(400, str(exc))
    except KeyError as exc:
        return _error_json(404, str(exc))
    except Exception as exc:
        return _error_json(500, str(exc))
    return web.json_response(record.to_dict())


async def handle_delete_plan_step(request: web.Request) -> web.Response:
    """DELETE /api/workspaces/{workspace_id}/plan/steps/{step_id}."""
    try:
        record = _workspace_service(request).delete_plan_step(
            request.match_info["workspace_id"],
            request.match_info["step_id"],
        )
    except KeyError as exc:
        return _error_json(404, str(exc))
    except Exception as exc:
        return _error_json(500, str(exc))
    return web.json_response(record.to_dict())


async def handle_run_plan_step(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/plan/steps/{step_id}/run."""
    try:
        record = await _workspace_service(request).run_plan_step(
            request.match_info["workspace_id"],
            request.match_info["step_id"],
            request.app["agent_loop"],
        )
    except KeyError as exc:
        return _error_json(404, str(exc))
    except ValueError as exc:
        return _error_json(400, str(exc))
    except Exception as exc:
        return _error_json(500, f"Step execution failed: {exc}")
    return web.json_response(record.to_dict())


async def handle_execute_plan_step(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/plan/execute."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    step_id = body.get("step_id")
    if not step_id or not str(step_id).strip():
        return _error_json(400, "step_id is required in JSON body")
    try:
        record = await _workspace_service(request).run_plan_step(
            request.match_info["workspace_id"],
            str(step_id).strip(),
            request.app["agent_loop"],
        )
    except KeyError as exc:
        return _error_json(404, str(exc))
    except ValueError as exc:
        return _error_json(400, str(exc))
    except Exception as exc:
        return _error_json(500, f"Step execution failed: {exc}")
    return web.json_response(record.to_dict())


async def handle_create_workflow_plan(request: web.Request) -> web.Response:
    """POST /api/workflows/plans."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    svc = _workflow_service(request)
    try:
        workspace_id = body.get("workspace_id") if isinstance(body.get("workspace_id"), str) else None
        if isinstance(body.get("plan"), dict):
            raw_plan = dict(body["plan"])
            if workspace_id:
                raw_plan["workspace_id"] = workspace_id
                created_from = raw_plan.get("created_from")
                if isinstance(created_from, dict):
                    raw_plan["created_from"] = {**created_from, "workspace_id": workspace_id}
            plan = svc.save_plan(raw_plan)
        else:
            goal = str(body.get("goal") or body.get("task") or "").strip()
            user_input = str(body.get("user_input") or body.get("request") or goal).strip()
            if not goal:
                return _error_json(400, "goal is required")
            variables = body.get("variables") if isinstance(body.get("variables"), dict) else {}
            plan = await svc.generate_plan(
                provider=request.app["agent_loop"].provider,
                goal=goal,
                user_input=user_input,
                title=str(body.get("title") or goal),
                scenario=str(body.get("scenario") or "general"),
                variables=variables,
                workspace_id=workspace_id,
            )
    except ValueError as exc:
        return _error_json(400, str(exc))
    except Exception as exc:
        return _error_json(500, f"Workflow plan creation failed: {exc}")
    return web.json_response(plan.to_dict())


async def handle_list_workflow_plans(request: web.Request) -> web.Response:
    """GET /api/workflows/plans."""
    workspace_id = request.query.get("workspace_id")
    plans = _workflow_service(request).plan_store.list(workspace_id=workspace_id)
    return web.json_response({"data": [plan.to_dict() for plan in plans]})


async def handle_update_workflow_plan(request: web.Request) -> web.Response:
    """PATCH /api/workflows/plans/{plan_id}."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    plan_id = request.match_info["plan_id"]
    try:
        current = _workflow_service(request).plan_store.get(plan_id)
        if current is None:
            return _error_json(404, f"Workflow plan not found: {plan_id}")
        raw = current.to_dict()
        raw.update(body)
        raw["id"] = plan_id
        plan = _workflow_service(request).save_plan(raw)
    except ValueError as exc:
        return _error_json(400, str(exc))
    except Exception as exc:
        return _error_json(500, str(exc))
    return web.json_response(plan.to_dict())


async def handle_confirm_workflow_plan(request: web.Request) -> web.Response:
    """POST /api/workflows/plans/{plan_id}/confirm."""
    try:
        plan = _workflow_service(request).confirm_plan(request.match_info["plan_id"])
    except KeyError as exc:
        return _error_json(404, str(exc))
    except Exception as exc:
        return _error_json(500, str(exc))
    return web.json_response(plan.to_dict())


async def handle_create_workflow_run(request: web.Request) -> web.Response:
    """POST /api/workflows/runs."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    plan_id = str(body.get("plan_id") or body.get("workflow_plan_id") or "").strip()
    if not plan_id:
        return _error_json(400, "plan_id is required")
    workspace_id = body.get("workspace_id") if isinstance(body.get("workspace_id"), str) else None
    try:
        run = _workflow_service(request).create_run(plan_id=plan_id, workspace_id=workspace_id)
    except KeyError as exc:
        return _error_json(404, str(exc))
    except ValueError as exc:
        return _error_json(400, str(exc))
    except Exception as exc:
        return _error_json(500, str(exc))
    return web.json_response(run.to_dict())


async def handle_list_workflow_runs(request: web.Request) -> web.Response:
    """GET /api/workflows/runs."""
    workspace_id = request.query.get("workspace_id")
    runs = _workflow_service(request).run_store.list(workspace_id=workspace_id)
    return web.json_response({"data": [run.to_dict() for run in runs]})


async def handle_run_workflow_step(request: web.Request) -> web.Response:
    """POST /api/workflows/runs/{run_id}/steps/{step_id}/run."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    try:
        run = await _workflow_service(request).run_step(
            run_id=request.match_info["run_id"],
            step_id=request.match_info["step_id"],
            agent_loop=request.app["agent_loop"],
            user_input=body.get("user_input") if isinstance(body.get("user_input"), str) else None,
        )
    except KeyError as exc:
        return _error_json(404, str(exc))
    except Exception as exc:
        return _error_json(500, f"Workflow step execution failed: {exc}")
    return web.json_response(run.to_dict())


async def handle_resume_workflow_run(request: web.Request) -> web.Response:
    """POST /api/workflows/runs/{run_id}/resume."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    try:
        run = await _workflow_service(request).resume_run(
            run_id=request.match_info["run_id"],
            agent_loop=request.app["agent_loop"],
            user_input=body.get("user_input") if isinstance(body.get("user_input"), str) else None,
        )
    except KeyError as exc:
        return _error_json(404, str(exc))
    except Exception as exc:
        return _error_json(500, f"Workflow resume failed: {exc}")
    return web.json_response(run.to_dict())


async def handle_get_workflow_run(request: web.Request) -> web.Response:
    """GET /api/workflows/runs/{run_id}."""
    try:
        payload = _workflow_service(request).run_payload(request.match_info["run_id"])
    except KeyError as exc:
        return _error_json(404, str(exc))
    except Exception as exc:
        return _error_json(500, str(exc))
    return web.json_response(payload)


async def handle_get_workspace_undo_history(request: web.Request) -> web.Response:
    """GET /api/workspaces/{workspace_id}/undo/history."""
    workspace_id = request.match_info["workspace_id"]
    svc = _workspace_service(request)
    if svc.get(workspace_id) is None:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    return web.json_response({"data": svc.list_undo_history(workspace_id)})


async def handle_undo_workspace(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/undo."""
    workspace_id = request.match_info["workspace_id"]
    svc = _workspace_service(request)
    if svc.get(workspace_id) is None:
        return _error_json(404, f"Workspace not found: {workspace_id}")
    steps_back = 1
    raw_text = await request.text()
    if raw_text.strip():
        try:
            body = _json.loads(raw_text)
        except _json.JSONDecodeError:
            return _error_json(400, "Invalid JSON body")
        if isinstance(body, dict) and "steps_back" in body:
            try:
                steps_back = int(body["steps_back"])
            except (TypeError, ValueError):
                return _error_json(400, "invalid_steps_back")
    try:
        record = svc.undo_to_steps(workspace_id, steps_back)
    except ValueError as exc:
        code = str(exc.args[0]) if exc.args else str(exc)
        if code in {"nothing_to_undo", "invalid_steps_back"}:
            return _error_json(400, code)
        raise
    return web.json_response(record.to_dict())


async def handle_lock_workspace_root(request: web.Request) -> web.Response:
    """POST /api/workspaces/{workspace_id}/lock-root."""
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    root_id = body.get("root_id")
    if not isinstance(root_id, str) or not root_id.strip():
        return _error_json(400, "Field 'root_id' must be a non-empty string")
    try:
        record = _workspace_service(request).lock_root(request.match_info["workspace_id"], root_id)
    except KeyError:
        return _error_json(404, f"Workspace not found: {request.match_info['workspace_id']}")
    return web.json_response(record.to_dict())


async def handle_unlock_workspace_root(request: web.Request) -> web.Response:
    """DELETE /api/workspaces/{workspace_id}/lock-root."""
    try:
        record = _workspace_service(request).unlock_root(request.match_info["workspace_id"])
    except KeyError:
        return _error_json(404, f"Workspace not found: {request.match_info['workspace_id']}")
    return web.json_response(record.to_dict())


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


# ---------------------------------------------------------------------------
# Browser CORS (static UI on another port / origin)
# ---------------------------------------------------------------------------


def _cors_allow_origin_for_request(request: web.Request) -> str | None:
    """Return ``Access-Control-Allow-Origin`` value, or None to omit (strict allowlist)."""
    rt = request.app.get("runtime_config")
    origins: list[str] = []
    if rt is not None and getattr(rt, "api", None) is not None:
        raw = getattr(rt.api, "cors_allow_origins", None) or []
        if isinstance(raw, (list, tuple)):
            origins = [str(x).strip() for x in raw if str(x).strip()]
    if not origins or origins == ["*"]:
        return "*"
    origin = (request.headers.get("Origin") or "").strip()
    if origin and origin in origins:
        return origin
    return None


@web.middleware
async def _cors_allow_browser_middleware(request: web.Request, handler):
    """Allow SPA / static frontends to call this API cross-origin (configurable)."""
    acao = _cors_allow_origin_for_request(request)
    base_headers = {
        "Access-Control-Allow-Methods": "GET, POST, PUT, PATCH, DELETE, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type, Authorization, Accept",
        "Access-Control-Max-Age": "86400",
    }
    if request.method == "OPTIONS":
        h = dict(base_headers)
        if acao is not None:
            h["Access-Control-Allow-Origin"] = acao
        return web.Response(status=204, headers=h)
    resp = await handler(request)
    if acao is not None:
        resp.headers.setdefault("Access-Control-Allow-Origin", acao)
    return resp


@web.middleware
async def _require_dbms_local_data_auth_middleware(request: web.Request, handler):
    rt = request.app.get("runtime_config")
    if rt is None or not getattr(rt, "dbms", None) or not rt.dbms.enabled:
        return await handler(request)
    if not (
        request.path.startswith("/api/library")
        or request.path.startswith("/api/desktop-organize")
        or request.path.startswith("/api/tool-access")
    ):
        return await handler(request)
    if request.method == "OPTIONS":
        return await handler(request)
    user = request.get("dbms_user") or get_dbms_user_from_token(request)
    if not user:
        if request.path.startswith("/api/desktop-organize"):
            target = "desktop organize"
        elif request.path.startswith("/api/tool-access"):
            target = "tool access"
        else:
            target = "library"
        return web.json_response(
            {
                "ok": False,
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": f"DBMS authentication required for {target}",
                },
            },
            status=401,
        )
    request["dbms_user"] = user
    return await handler(request)


# ---------------------------------------------------------------------------
# Bundled Web UI (Vite dist) — same origin as API
# ---------------------------------------------------------------------------


def _discover_web_dist() -> Path | None:
    """Resolve ``web/dist`` (``index.html``) for serving alongside the API."""
    env = (os.environ.get("UNIFLO_WEB_DIST") or "").strip()
    if env:
        p = Path(env).expanduser().resolve()
        if (p / "index.html").is_file():
            return p
    candidates = [
        Path.cwd() / "web" / "dist",
        Path(__file__).resolve().parents[2] / "web" / "dist",
    ]
    for c in candidates:
        if (c / "index.html").is_file():
            return c.resolve()
    return None


def _mount_web_ui(app: web.Application, root: Path) -> None:
    """Register static assets + SPA fallback (must run after all API routes)."""
    root = root.resolve()
    assets = root / "assets"
    if assets.is_dir():
        app.router.add_static("/assets", assets)

    async def _web_index(_request: web.Request) -> web.StreamResponse:
        return web.FileResponse(root / "index.html")

    app.router.add_get("/", _web_index)

    async def _web_spa(request: web.Request) -> web.StreamResponse:
        """非 API 路径回退到 ``index.html``。

        若某条 ``/api/*`` 未注册（例如旧进程未含市场路由），不得返回 HTML，否则前端会误判为「非 JSON」。
        """
        path = request.path or ""
        if path.startswith("/api/") or path.startswith("/v1/"):
            return web.json_response(
                {
                    "ok": False,
                    "error": {
                        "code": "NOT_FOUND",
                        "message": f"No handler for {request.method} {path}. Restart uniflo serve after upgrade.",
                    },
                },
                status=404,
            )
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
# Task 19: Runtime Config APIs
# ---------------------------------------------------------------------------

async def handle_get_config(request: web.Request) -> web.Response:
    """GET /api/config - 获取当前运行时配置（供前端设置页使用）"""
    from uniflo.config.loader import load_config, get_config_path
    try:
        config = load_config()
        config_path = get_config_path()
        
        # 定义哪些字段修改后需要重启
        restart_required_fields = [
            "agents.workspace",  # 工作区修改需要重启
            "api.port",        # 端口修改需要重启
            "api.host",        # 绑定地址修改需要重启
            "dbms.enabled",    # DBMS 开关需要重启
        ]
        
        # 构建 providers 信息（脱敏，只返回是否配置）
        providers_info = {}
        if hasattr(config, 'providers') and config.providers:
            for name in dir(config.providers):
                if name.startswith("_"):
                    continue
                provider_cfg = getattr(config.providers, name, None)
                # 只包含有 api_key 属性的 ProviderConfig 对象
                if provider_cfg and hasattr(provider_cfg, "api_key"):
                    has_key = bool(getattr(provider_cfg, "api_key", None))
                    api_base = getattr(provider_cfg, "api_base", None)
                    providers_info[name] = {
                        "configured": has_key,
                        "api_base": api_base,
                    }
        
        # 构建 MCP 服务器列表
        mcp_servers = []
        tools_cfg = getattr(config, 'tools', None)
        if tools_cfg and getattr(tools_cfg, 'mcp_servers', None):
            for name, cfg in tools_cfg.mcp_servers.items():
                server_type = getattr(cfg, "type", "stdio")
                if server_type not in ("stdio", "sse", "streamableHttp"):
                    server_type = "stdio"
                mcp_servers.append({
                    "name": name,
                    "type": server_type,
                    "enabled": getattr(cfg, "enabled", True),
                })
        
        return web.json_response({
            "ok": True,
            "data": {
                "meta": {
                    "config_path": str(config_path),
                    "restart_required_fields": restart_required_fields,
                },
                "agents": {
                    "provider": config.agents.defaults.provider,
                    "model": config.agents.defaults.model,
                    "workspace": config.agents.defaults.workspace,
                    "temperature": config.agents.defaults.temperature,
                    "max_tokens": config.agents.defaults.max_tokens,
                    "timezone": config.agents.defaults.timezone,
                    "context_window_tokens": config.agents.defaults.context_window_tokens,
                    "max_tool_results": config.agents.defaults.max_tool_result_chars,
                    "max_iterations": config.agents.defaults.max_tool_iterations,
                    "retry_mode": config.agents.defaults.provider_retry_mode,
                },
                "api": {
                    "port": config.api.port,
                    "host": config.api.host,
                    "timeout": config.api.timeout,
                },
                "providers": providers_info,
                "dbms": {
                    "enabled": config.dbms.enabled,
                    "ui_auth_scope": config.dbms.ui_auth_scope,
                    "require_auth_for_chat": config.dbms.require_auth_for_chat,
                },
                "mcp": {
                    "servers": mcp_servers,
                },
                "tools": {
                    "mcp_servers": {name: {"enabled": getattr(cfg, "enabled", True)} 
                                    for name, cfg in (getattr(config, 'tools', None) and getattr(config.tools, 'mcp_servers', None) or {}).items()},
                    "disabled_skills": getattr(config.agents.defaults, 'disabled_skills', None) or [],
                },
                "storage": {
                    "assets_roots": (getattr(config, 'storage', None) and config.storage.assets_roots) or [],
                },
            }
        })
    except Exception as e:
        logger.error(f"Failed to load config: {e}")
        return _error_json(500, "Failed to load configuration")


async def handle_save_config(request: web.Request) -> web.Response:
    """POST /api/config - 保存运行时配置"""
    from uniflo.config.loader import load_config, save_config
    try:
        body = await request.json()
        config = load_config()
        
        affected_fields = []
        warnings = []
        
        # Update agent config (新格式: agents直接包含字段)
        if "agents" in body:
            agents = body["agents"]
            if "provider" in agents:
                config.agents.defaults.provider = agents["provider"]
                affected_fields.append("agents.provider")
            if "model" in agents:
                config.agents.defaults.model = agents["model"]
                affected_fields.append("agents.model")
            if "workspace" in agents:
                config.agents.defaults.workspace = agents["workspace"]
                affected_fields.append("agents.workspace")
            if "temperature" in agents:
                config.agents.defaults.temperature = float(agents["temperature"])
                affected_fields.append("agents.temperature")
            if "max_tokens" in agents:
                config.agents.defaults.max_tokens = int(agents["max_tokens"])
                affected_fields.append("agents.max_tokens")
            if "timezone" in agents:
                config.agents.defaults.timezone = agents["timezone"]
                affected_fields.append("agents.timezone")
            if "context_window_tokens" in agents:
                config.agents.defaults.context_window_tokens = int(agents["context_window_tokens"])
                affected_fields.append("agents.context_window_tokens")
            if "max_iterations" in agents:
                config.agents.defaults.max_tool_iterations = int(agents["max_iterations"])
                affected_fields.append("agents.max_iterations")
            if "retry_mode" in agents:
                config.agents.defaults.provider_retry_mode = agents["retry_mode"]
                affected_fields.append("agents.retry_mode")
        
        # Update API config
        if "api" in body:
            api = body["api"]
            if "port" in api:
                config.api.port = int(api["port"])
                affected_fields.append("api.port")
            if "host" in api:
                config.api.host = api["host"]
                affected_fields.append("api.host")
            if "timeout" in api:
                config.api.timeout = float(api["timeout"])
                affected_fields.append("api.timeout")
        
        # Update provider API keys
        if "providers" in body:
            for provider_name, provider_data in body["providers"].items():
                if not hasattr(config.providers, provider_name):
                    continue
                provider_cfg = getattr(config.providers, provider_name)
                if provider_cfg and isinstance(provider_data, dict):
                    if "api_key" in provider_data and provider_data["api_key"]:
                        # 只更新非空的 API key
                        provider_cfg.api_key = provider_data["api_key"]
                        affected_fields.append(f"providers.{provider_name}.api_key")
        
        # Update DBMS config
        if "dbms" in body:
            dbms = body["dbms"]
            if "enabled" in dbms:
                config.dbms.enabled = bool(dbms["enabled"])
                affected_fields.append("dbms.enabled")
            if "ui_auth_scope" in dbms:
                config.dbms.ui_auth_scope = dbms["ui_auth_scope"]
                affected_fields.append("dbms.ui_auth_scope")
            if "require_auth_for_chat" in dbms:
                config.dbms.require_auth_for_chat = bool(dbms["require_auth_for_chat"])
                affected_fields.append("dbms.require_auth_for_chat")
        
        # Update tools
        if "tools" in body:
            if "disabled_skills" in body["tools"]:
                config.tools.disabled_skills = body["tools"]["disabled_skills"]
                affected_fields.append("tools.disabled_skills")
        
        # Update storage
        if "storage" in body and "assets_roots" in body["storage"]:
            config.storage.assets_roots = body["storage"]["assets_roots"]
            affected_fields.append("storage.assets_roots")
        
        # 检查哪些字段需要重启
        restart_required_fields = [
            "agents.workspace",
            "api.port",
            "api.host",
            "dbms.enabled",
        ]
        requires_restart = any(
            f == field or f.startswith(f"{field}.")
            for field in affected_fields
            for f in restart_required_fields
        )
        
        # 保存配置到文件
        save_config(config)
        
        # Hot reload config (对于某些字段)
        if not requires_restart:
            try:
                from uniflo.agent.loop import reload_config_all
                reload_config_all(config)
            except Exception as e:
                logger.warning(f"Failed to hot reload config: {e}")
                warnings.append(f"热重载失败: {e}")
        
        return web.json_response({
            "ok": True,
            "success": True,
            "message": "Configuration saved successfully",
            "requires_restart": requires_restart,
            "affected_fields": affected_fields,
            "warnings": warnings if warnings else None,
        })
    except Exception as e:
        logger.error(f"Failed to save config: {e}")
        return _error_json(500, f"Failed to save configuration: {e}")


# ---------------------------------------------------------------------------
# Task 20: Cron Tasks APIs
# ---------------------------------------------------------------------------

def _format_cron_interval(ms: int | None) -> str:
    if not ms or ms <= 0:
        return "every"
    units = [
        ("d", 86_400_000),
        ("h", 3_600_000),
        ("m", 60_000),
        ("s", 1_000),
    ]
    for suffix, unit_ms in units:
        if ms % unit_ms == 0:
            return f"{ms // unit_ms}{suffix}"
    return f"{ms}ms"


def _format_cron_schedule(schedule: Any) -> str:
    kind = getattr(schedule, "kind", None)
    if kind == "every":
        return f"every {_format_cron_interval(getattr(schedule, 'every_ms', None))}"
    if kind == "cron":
        expr = getattr(schedule, "expr", None) or "* * * * *"
        tz = getattr(schedule, "tz", None)
        return f"Cron: {expr}" + (f" ({tz})" if tz else "")
    if kind == "at":
        return f"at {getattr(schedule, 'at_ms', '')}".strip()
    return str(schedule) if schedule is not None else "unknown"


def _format_cron_time(ms: int | None) -> str | None:
    if not ms:
        return None
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ms / 1000))


def _cron_job_payload(job: Any) -> dict[str, Any]:
    payload = getattr(job, "payload", None)
    state = getattr(job, "state", None)
    message = getattr(payload, "message", "") if payload is not None else ""
    preview = message[:50] + "..." if len(message) > 50 else message
    payload_kind = getattr(payload, "kind", "agent_turn") if payload is not None else "agent_turn"
    is_system = payload_kind == "system_event" or getattr(job, "name", None) == "dream"
    run_history = []
    for record in getattr(state, "run_history", []) if state is not None else []:
        run_history.append({
            "run_at_display": _format_cron_time(getattr(record, "run_at_ms", None)),
            "status": getattr(record, "status", None),
            "duration_ms": getattr(record, "duration_ms", None),
            "error": getattr(record, "error", None),
        })
    return {
        "id": getattr(job, "id", ""),
        "name": getattr(job, "name", None) or getattr(job, "id", ""),
        "enabled": bool(getattr(job, "enabled", False)),
        "is_system": is_system,
        "schedule": {"display": _format_cron_schedule(getattr(job, "schedule", None))},
        "payload": {
            "kind": "system_event" if is_system else "agent",
            "message_preview": preview,
            "deliver": getattr(payload, "deliver", False) if payload is not None else False,
            "channel": getattr(payload, "channel", None) if payload is not None else None,
        },
        "state": {
            "next_run_display": _format_cron_time(getattr(state, "next_run_at_ms", None)) if state is not None else None,
            "last_run_display": _format_cron_time(getattr(state, "last_run_at_ms", None)) if state is not None else None,
            "last_status": getattr(state, "last_status", None) if state is not None else None,
            "last_error": getattr(state, "last_error", None) if state is not None else None,
            "run_history": run_history,
        },
    }


def _cron_service_status(cron_service: Any, tasks: list[dict[str, Any]]) -> dict[str, Any]:
    if cron_service is None:
        return {"enabled": False, "jobs_count": 0}
    status = cron_service.status() if hasattr(cron_service, "status") else {}
    return {
        "enabled": True,
        "jobs_count": int(status.get("jobs_count", len(tasks))),
    }


async def handle_cron_tasks(request: web.Request) -> web.Response:
    """GET /api/cron/tasks - 获取所有定时任务"""
    cron_service = request.app.get("cron_service")
    if cron_service is None:
        payload = {"tasks": [], "service_status": {"enabled": False, "jobs_count": 0}}
        return web.json_response({"ok": True, "data": payload, **payload})
    
    try:
        jobs = cron_service.list_jobs(include_disabled=True) if hasattr(cron_service, "list_jobs") else []
        tasks = [_cron_job_payload(job) for job in jobs]
        payload = {"tasks": tasks, "service_status": _cron_service_status(cron_service, tasks)}
        return web.json_response({"ok": True, "data": payload, **payload})
    except Exception as e:
        logger.error(f"Failed to get cron tasks: {e}")
        return _error_json(500, f"Failed to get cron tasks: {e}")


async def handle_cron_task_get(request: web.Request) -> web.Response:
    """GET /api/cron/tasks/{task_id} - 获取单个定时任务"""
    cron_service = request.app.get("cron_service")
    if cron_service is None:
        return _error_json(404, "Cron task not found")
    task_id = request.match_info.get("task_id", "")
    job = cron_service.get_job(task_id) if hasattr(cron_service, "get_job") else None
    if job is None:
        return _error_json(404, "Cron task not found")
    return web.json_response(_cron_job_payload(job))


async def handle_cron_task_enable(request: web.Request) -> web.Response:
    """POST /api/cron/tasks/{task_id}/enable - 启用/禁用定时任务"""
    cron_service = request.app.get("cron_service")
    if cron_service is None:
        return _error_json(404, "Cron task not found")
    
    task_id = request.match_info.get("task_id", "")
    try:
        body = await request.json()
        enabled = bool(body.get("enabled", True))
        job = cron_service.enable_job(task_id, enabled) if hasattr(cron_service, "enable_job") else None
        if job is None:
            return _error_json(404, "Cron task not found")
        task = _cron_job_payload(job)
        return web.json_response({
            "ok": True,
            "success": True,
            "task": task,
            "data": task,
        })
    except Exception as e:
        logger.error(f"Failed to enable/disable cron task: {e}")
        return _error_json(500, f"Failed to update task: {e}")


async def handle_cron_task_delete(request: web.Request) -> web.Response:
    """DELETE /api/cron/tasks/{task_id} - 删除定时任务"""
    cron_service = request.app.get("cron_service")
    if cron_service is None:
        return web.json_response({"ok": True, "success": False, "result": "not_found"})
    
    task_id = request.match_info.get("task_id", "")
    try:
        job = cron_service.get_job(task_id) if hasattr(cron_service, "get_job") else None
        if job is not None and (getattr(getattr(job, "payload", None), "kind", None) == "system_event" or getattr(job, "name", None) == "dream"):
            return web.json_response({"ok": True, "success": False, "result": "protected"})
        result = cron_service.remove_job(task_id) if hasattr(cron_service, "remove_job") else "not_found"
        return web.json_response({
            "ok": True,
            "success": result == "removed",
            "result": result,
        })
    except Exception as e:
        logger.error(f"Failed to delete cron task: {e}")
        return _error_json(500, f"Failed to delete task: {e}")


async def handle_cron_task_run(request: web.Request) -> web.Response:
    """POST /api/cron/tasks/{task_id}/run - 手动运行定时任务"""
    cron_service = request.app.get("cron_service")
    if cron_service is None:
        return _error_json(404, "Cron task not found")
    
    task_id = request.match_info.get("task_id", "")
    try:
        body = await request.json() if request.can_read_body else {}
        job = cron_service.get_job(task_id) if hasattr(cron_service, "get_job") else None
        if job is None:
            return _error_json(404, "Cron task not found")
        force = bool(body.get("force", False)) if isinstance(body, dict) else False
        if not force and not getattr(job, "enabled", False):
            return web.json_response({"ok": True, "success": False, "status": "disabled"})
        success = await cron_service.run_job(task_id, force=force) if hasattr(cron_service, "run_job") else False
        return web.json_response({
            "ok": True,
            "success": bool(success),
            "status": "queued" if success else "not_found",
        })
    except Exception as e:
        logger.error(f"Failed to run cron task: {e}")
        return web.json_response({
            "ok": True,
            "success": False,
            "error": str(e)
        })


# ---------------------------------------------------------------------------
# App factory
# ---------------------------------------------------------------------------


def create_app(
    agent_loop,
    model_name: str = "uniflo",
    request_timeout: float = 480.0,
    *,
    runtime_config: Config | None = None,
    cron_service=None,
) -> web.Application:
    """Create the aiohttp application.

    Args:
        agent_loop: An initialized AgentLoop instance.
        model_name: Model name reported in responses.
        request_timeout: Non-stream and base cap (seconds). Streaming uses
        ``max(request_timeout, 480)`` unless ``UNIFLO_API_STREAM_TOTAL_TIMEOUT_S`` is set.
        runtime_config: Full uniflo config (optional). When ``dbms.enabled``, registers
        DBMS routes, pool lifecycle, and optional chat JWT gate.
        cron_service: CronService instance for task scheduling (optional).
    """
    from uniflo.config.env_bootstrap import load_uniflo_dotenv

    load_uniflo_dotenv()

    middlewares: list[Any] = [_cors_allow_browser_middleware]
    if runtime_config is not None and runtime_config.dbms.enabled:
        from uniflo.dbms.audit_async import dbms_request_audit_middleware, workspace_write_admin_middleware
        from uniflo.dbms.auth import create_require_dbms_chat_middleware, dbms_api_bearer_middleware

        middlewares.append(
            create_require_dbms_chat_middleware(runtime_config.dbms.require_auth_for_chat)
        )
        middlewares.append(workspace_write_admin_middleware)
        middlewares.append(dbms_api_bearer_middleware)
        middlewares.append(_require_dbms_local_data_auth_middleware)
        middlewares.append(dbms_request_audit_middleware)

    app = web.Application(
        middlewares=middlewares,
        # 须 ≥ 单文件 ``MAX_FILE_SIZE`` + multipart 边界与表单字段开销，否则 aiohttp 先 413。
        client_max_size=MAX_FILE_SIZE + 32 * 1024 * 1024,
    )
    app["runtime_config"] = runtime_config
    app["agent_loop"] = agent_loop
    app["tool_access_service"] = getattr(agent_loop, "tool_access", None)
    app["model_name"] = model_name
    app["request_timeout"] = request_timeout
    app["session_locks"] = {}  # per-user locks, keyed by session_key
    app[_ACTIVE_CHAT_TASKS_KEY] = {}  # active streaming chat tasks, keyed by session_key
    app["_chat_stream_metrics"] = {"dropped_after_disconnect": 0}
    workspace = Path(getattr(agent_loop, "workspace", Path.home() / ".uniflo" / "workspace"))
    app["workspace_root"] = workspace.resolve()
    run_store = RunStore(workspace / "runs" / "runs.json")
    trace_store = TraceStore(workspace / "trace" / "events.jsonl")
    asset_store = AssetStore(workspace / "assets" / "assets.json")
    app["trace_store"] = trace_store
    app["asset_store"] = asset_store
    app["run_service"] = RunService(store=run_store, trace_store=trace_store)
    app["workspace_service"] = TaskWorkspaceService.for_runtime_workspace(workspace)
    app["workflow_service"] = WorkflowService.for_runtime_workspace(workspace)
    app["workspace_service"].workflow_service = app["workflow_service"]
    app["library_service"] = LibraryService()
    app["desktop_organize_service"] = DesktopOrganizeService(
        provider_getter=lambda: getattr(agent_loop, "provider", None),
        model_getter=lambda: getattr(agent_loop, "model", None) or model_name,
    )
    app["second_level_skill_service"] = SecondLevelSkillService(
        root=workspace / "skills" / "second_level",
        run_store=run_store,
    )
    # Task 20: Cron service for task scheduling
    app["cron_service"] = cron_service

    app.router.add_get("/v1/chat/completions", handle_chat_completions_get)
    app.router.add_options("/v1/chat/completions", handle_chat_completions_options)
    app.router.add_post("/v1/chat/completions", handle_chat_completions)
    app.router.add_get("/v1/models", handle_models)
    app.router.add_get("/health", handle_health)
    app.router.add_get("/api/chat/sessions/{session_id}", handle_get_chat_session)
    app.router.add_post("/api/chat/sessions/{session_id}/cancel", handle_cancel_chat_session)
    app.router.add_get("/api/github-issue-watch/poll", handle_github_issue_watch_poll)
    app.router.add_post("/api/render/markdown", handle_render_markdown)
    app.router.add_get("/api/voice-corrections", handle_voice_corrections_get)
    app.router.add_put("/api/voice-corrections", handle_voice_corrections_put)
    app.router.add_get("/api/fancy/download", handle_fancy_download)
    app.router.add_get("/api/runtime/status", handle_runtime_status)
    app.router.add_get("/api/workspace/roots", handle_workspace_roots)
    app.router.add_post("/api/workspace/roots", handle_create_workspace_root)
    app.router.add_delete("/api/workspace/roots/{root_id}", handle_delete_workspace_root)
    app.router.add_get("/api/workspace/list", handle_workspace_list)
    app.router.add_get("/api/workspace/search", handle_workspace_search)
    app.router.add_post("/api/workspace/search/semantic-rank", handle_workspace_semantic_rank)
    app.router.add_get("/api/workspace/stats", handle_workspace_stats)
    app.router.add_post("/api/library/import", handle_library_import)
    register_library_routes(app)
    app.router.add_get("/api/tool-access/requests/{request_id}", handle_tool_access_request_get)
    app.router.add_post("/api/tool-access/requests/{request_id}/decision", handle_tool_access_decision)
    app.router.add_get("/api/tool-access/grants", handle_tool_access_grants)
    app.router.add_post("/api/tool-access/grants", handle_tool_access_grant_create)
    app.router.add_delete("/api/tool-access/grants/{grant_id}", handle_tool_access_grant_delete)
    app.router.add_post("/api/tool-access/grants/revoke-session", handle_tool_access_grants_revoke_session)
    app.router.add_post("/api/tool-access/file-blocked/{event_id}/decision", handle_tool_access_file_blocked_decision)
    app.router.add_get("/api/tool-access/snapshots", handle_tool_access_snapshots)
    app.router.add_get("/api/tool-access/snapshots/{snapshot_id}", handle_tool_access_snapshot_get)
    app.router.add_post("/api/tool-access/snapshots/{snapshot_id}/restore", handle_tool_access_snapshot_restore)
    app.router.add_delete("/api/tool-access/snapshots/{snapshot_id}", handle_tool_access_snapshot_delete)
    app.router.add_get("/api/desktop-organize/status", handle_desktop_organize_status)
    app.router.add_post("/api/desktop-organize/plan", handle_desktop_organize_plan)
    app.router.add_post("/api/desktop-organize/apply", handle_desktop_organize_apply)
    app.router.add_get("/api/desktop-organize/snapshots", handle_desktop_organize_snapshots)
    app.router.add_get("/api/desktop-organize/snapshots/{snapshot_id}", handle_desktop_organize_snapshot)
    app.router.add_post("/api/desktop-organize/snapshots/{snapshot_id}/restore", handle_desktop_organize_restore)
    app.router.add_delete("/api/desktop-organize/snapshots/{snapshot_id}", handle_desktop_organize_delete_snapshot)
    app.router.add_post("/api/runs", handle_create_run)
    app.router.add_get("/api/runs", handle_list_runs)
    app.router.add_get("/api/runs/{run_id}/trace", handle_get_run_trace)
    app.router.add_get("/api/runs/{run_id}", handle_get_run)
    app.router.add_get("/api/assets", handle_list_assets)
    app.router.add_get("/api/assets/{asset_id}", handle_get_asset)
    app.router.add_get("/api/catalog/schema", handle_catalog_schema)
    app.router.add_get("/api/catalog/items", handle_catalog_items)
    # Task 19: Runtime Config APIs
    app.router.add_get("/api/config", handle_get_config)
    app.router.add_post("/api/config", handle_save_config)
    # Task 20: Cron Tasks APIs
    app.router.add_get("/api/cron/tasks", handle_cron_tasks)
    app.router.add_get("/api/cron/tasks/{task_id}", handle_cron_task_get)
    app.router.add_post("/api/cron/tasks/{task_id}/enable", handle_cron_task_enable)
    app.router.add_delete("/api/cron/tasks/{task_id}", handle_cron_task_delete)
    app.router.add_post("/api/cron/tasks/{task_id}/run", handle_cron_task_run)
    app.router.add_get("/api/market/meta", handle_market_meta)
    app.router.add_get("/api/market/items", handle_market_items)
    app.router.add_post("/api/market/install", handle_market_install)
    app.router.add_post("/api/market/uninstall", handle_market_uninstall)
    app.router.add_post("/api/market/user-items", handle_market_user_items_create)
    app.router.add_patch("/api/market/user-items", handle_market_user_items_patch)
    app.router.add_delete("/api/market/user-items", handle_market_user_items_delete)
    app.router.add_post("/api/workspaces", handle_create_workspace)
    app.router.add_get("/api/workspaces", handle_list_workspaces)
    app.router.add_get("/api/workspaces/{workspace_id}", handle_get_workspace)
    app.router.add_patch("/api/workspaces/{workspace_id}", handle_update_workspace)
    app.router.add_delete("/api/workspaces/{workspace_id}", handle_delete_workspace)
    app.router.add_post("/api/workspaces/{workspace_id}/context", handle_add_workspace_context)
    app.router.add_post("/api/workspaces/{workspace_id}/context/files", handle_add_workspace_file_context)
    app.router.add_post("/api/workspaces/{workspace_id}/context/uploads", handle_upload_workspace_context)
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
    app.router.add_patch("/api/workspaces/{workspace_id}/todos/{todo_id}", handle_update_workspace_todo)
    app.router.add_delete("/api/workspaces/{workspace_id}/todos/{todo_id}", handle_delete_workspace_todo)
    app.router.add_get("/api/workspaces/{workspace_id}/runs", handle_get_workspace_runs)
    app.router.add_get("/api/workspaces/{workspace_id}/ledger", handle_get_workspace_ledger)
    app.router.add_post("/api/workspaces/{workspace_id}/generate-plan", handle_generate_workspace_plan)
    app.router.add_post("/api/workspaces/{workspace_id}/plan/confirm", handle_confirm_workspace_plan)
    app.router.add_post("/api/workspaces/{workspace_id}/plan/steps", handle_append_plan_step)
    app.router.add_patch("/api/workspaces/{workspace_id}/plan/steps/{step_id}", handle_update_plan_step)
    app.router.add_delete("/api/workspaces/{workspace_id}/plan/steps/{step_id}", handle_delete_plan_step)
    app.router.add_post("/api/workspaces/{workspace_id}/plan/execute", handle_execute_plan_step)
    app.router.add_post("/api/workspaces/{workspace_id}/plan/steps/{step_id}/run", handle_run_plan_step)
    app.router.add_get("/api/workspaces/{workspace_id}/undo/history", handle_get_workspace_undo_history)
    app.router.add_post("/api/workspaces/{workspace_id}/undo", handle_undo_workspace)
    app.router.add_post("/api/workspaces/{workspace_id}/lock-root", handle_lock_workspace_root)
    app.router.add_delete("/api/workspaces/{workspace_id}/lock-root", handle_unlock_workspace_root)
    app.router.add_post("/api/workflows/plans", handle_create_workflow_plan)
    app.router.add_get("/api/workflows/plans", handle_list_workflow_plans)
    app.router.add_patch("/api/workflows/plans/{plan_id}", handle_update_workflow_plan)
    app.router.add_post("/api/workflows/plans/{plan_id}/confirm", handle_confirm_workflow_plan)
    app.router.add_post("/api/workflows/runs", handle_create_workflow_run)
    app.router.add_get("/api/workflows/runs", handle_list_workflow_runs)
    app.router.add_post("/api/workflows/runs/{run_id}/steps/{step_id}/run", handle_run_workflow_step)
    app.router.add_post("/api/workflows/runs/{run_id}/resume", handle_resume_workflow_run)
    app.router.add_get("/api/workflows/runs/{run_id}", handle_get_workflow_run)
    app.router.add_post(
        "/api/second-level-skills/from-run",
        handle_create_second_level_skill_from_run,
    )
    app.router.add_post("/api/second-level-skills", handle_create_second_level_skill)
    app.router.add_get("/api/second-level-skills", handle_list_second_level_skills)
    app.router.add_post(
        "/api/second-level-skills/{skill_id}/run",
        handle_run_second_level_skill,
    )
    app.router.add_patch(
        "/api/second-level-skills/{skill_id}",
        handle_patch_second_level_skill,
    )
    app.router.add_delete(
        "/api/second-level-skills/{skill_id}",
        handle_delete_second_level_skill,
    )
    app.router.add_get(
        "/api/second-level-skills/{skill_id}",
        handle_get_second_level_skill,
    )

    if runtime_config is not None and runtime_config.dbms.enabled:
        from uniflo.dbms.audit_async import start_dbms_audit_worker, stop_dbms_audit_worker
        from uniflo.dbms.pool import close_dbms_pool, init_dbms_pool
        from uniflo.dbms.routes import setup_dbms_routes

        async def _dbms_startup(app_: web.Application) -> None:
            await init_dbms_pool(app_, runtime_config.dbms.database_url)
            start_dbms_audit_worker(app_)
            from uniflo.dbms.login_rate_limit import LoginRateLimiter

            app_["dbms_login_limiter"] = LoginRateLimiter(runtime_config.dbms.login_rate_limit_per_minute)

        async def _dbms_cleanup(app_: web.Application) -> None:
            await stop_dbms_audit_worker(app_)
            await close_dbms_pool(app_)

        app.on_startup.append(_dbms_startup)
        app.on_cleanup.append(_dbms_cleanup)
        setup_dbms_routes(app)

    web_dist = _discover_web_dist()
    if web_dist is not None:
        _mount_web_ui(app, web_dist)
        app["web_dist"] = str(web_dist)
    return app
