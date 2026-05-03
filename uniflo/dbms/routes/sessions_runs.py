"""DBMS chat sessions and runs (list / create)."""

from __future__ import annotations

import uuid
from typing import Any

from aiohttp import web

from ._shared import json_error, pool


def _iso(dt: Any) -> Any:
    if hasattr(dt, "isoformat"):
        return dt.isoformat()
    return dt


async def list_sessions_handler(request: web.Request) -> web.Response:
    user = request.get("dbms_user")
    if not user:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    role = str(user.get("role", ""))
    uid = str(user.get("sub", ""))
    try:
        page = int(request.query.get("page", "1"))
        size = int(request.query.get("size", "20"))
    except (TypeError, ValueError):
        page, size = 1, 20
    if page < 1:
        page = 1
    if size < 1 or size > 100:
        size = 20
    offset = (page - 1) * size
    pl = pool(request)
    async with pl.acquire() as conn:
        if role == "admin":
            total = await conn.fetchval("SELECT COUNT(*) FROM dbms_chat_sessions")
            rows = await conn.fetch(
                """
                SELECT session_id, user_id, title, model, external_session_key, created_at, updated_at
                FROM dbms_chat_sessions
                ORDER BY updated_at DESC
                LIMIT $1 OFFSET $2
                """,
                size,
                offset,
            )
        else:
            total = await conn.fetchval(
                "SELECT COUNT(*) FROM dbms_chat_sessions WHERE user_id = $1::uuid",
                uid,
            )
            rows = await conn.fetch(
                """
                SELECT session_id, user_id, title, model, external_session_key, created_at, updated_at
                FROM dbms_chat_sessions
                WHERE user_id = $1::uuid
                ORDER BY updated_at DESC
                LIMIT $2 OFFSET $3
                """,
                uid,
                size,
                offset,
            )
    items = []
    for r in rows:
        d = dict(r)
        d["session_id"] = str(d["session_id"])
        d["user_id"] = str(d["user_id"])
        d["created_at"] = _iso(d.get("created_at"))
        d["updated_at"] = _iso(d.get("updated_at"))
        items.append(d)
    return web.json_response(
        {"ok": True, "data": {"items": items, "total": int(total or 0), "page": page, "size": size}}
    )


async def create_session_handler(request: web.Request) -> web.Response:
    user = request.get("dbms_user")
    if not user:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    uid = str(user.get("sub", ""))
    try:
        body = await request.json()
    except Exception:
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    if not isinstance(body, dict):
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    title = body.get("title")
    title_s = str(title).strip()[:512] if title is not None else None
    if title_s == "":
        title_s = None
    model = body.get("model")
    model_s = str(model).strip()[:256] if model is not None else None
    if model_s == "":
        model_s = None
    ext = body.get("external_session_key")
    ext_s = str(ext).strip()[:256] if ext is not None else None
    if ext_s == "":
        ext_s = None

    pl = pool(request)
    async with pl.acquire() as conn:
        sid = await conn.fetchval(
            """
            INSERT INTO dbms_chat_sessions (user_id, title, model, external_session_key)
            VALUES ($1::uuid, $2, $3, $4)
            RETURNING session_id::text
            """,
            uid,
            title_s,
            model_s,
            ext_s,
        )
    return web.json_response({"ok": True, "data": {"session_id": sid}})


async def list_session_runs_handler(request: web.Request) -> web.Response:
    user = request.get("dbms_user")
    if not user:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    sid = (request.match_info.get("session_id") or "").strip()
    if not sid:
        return json_error("NOT_FOUND", "Missing session_id", status=404)
    try:
        uuid.UUID(sid)
    except ValueError:
        return json_error("BAD_REQUEST", "Invalid session_id", status=400)
    role = str(user.get("role", ""))
    uid = str(user.get("sub", ""))
    try:
        page = int(request.query.get("page", "1"))
        size = int(request.query.get("size", "30"))
    except (TypeError, ValueError):
        page, size = 1, 30
    if page < 1:
        page = 1
    if size < 1 or size > 200:
        size = 30
    offset = (page - 1) * size
    pl = pool(request)
    async with pl.acquire() as conn:
        sess = await conn.fetchrow(
            "SELECT user_id FROM dbms_chat_sessions WHERE session_id = $1::uuid",
            sid,
        )
        if not sess:
            return json_error("NOT_FOUND", "Session not found", status=404)
        if role != "admin" and str(sess["user_id"]) != uid:
            return json_error("FORBIDDEN", "Not your session", status=403)
        total = await conn.fetchval(
            "SELECT COUNT(*) FROM dbms_chat_runs WHERE session_id = $1::uuid",
            sid,
        )
        rows = await conn.fetch(
            """
            SELECT run_id, session_id, user_id, request_preview, response_preview,
                   prompt_tokens, completion_tokens, duration_ms, status, source_run_id, created_at
            FROM dbms_chat_runs
            WHERE session_id = $1::uuid
            ORDER BY run_id DESC
            LIMIT $2 OFFSET $3
            """,
            sid,
            size,
            offset,
        )
    items = []
    for r in rows:
        d = dict(r)
        d["session_id"] = str(d["session_id"])
        d["user_id"] = str(d["user_id"])
        d["created_at"] = _iso(d.get("created_at"))
        items.append(d)
    return web.json_response(
        {"ok": True, "data": {"items": items, "total": int(total or 0), "page": page, "size": size}}
    )


async def get_session_handler(request: web.Request) -> web.Response:
    user = request.get("dbms_user")
    if not user:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    sid = (request.match_info.get("session_id") or "").strip()
    if not sid:
        return json_error("NOT_FOUND", "Missing session_id", status=404)
    try:
        uuid.UUID(sid)
    except ValueError:
        return json_error("BAD_REQUEST", "Invalid session_id", status=400)
    role = str(user.get("role", ""))
    uid = str(user.get("sub", ""))
    pl = pool(request)
    async with pl.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT session_id, user_id, title, model, external_session_key, created_at, updated_at
            FROM dbms_chat_sessions WHERE session_id = $1::uuid
            """,
            sid,
        )
        if not row:
            return json_error("NOT_FOUND", "Session not found", status=404)
        if role != "admin" and str(row["user_id"]) != uid:
            return json_error("FORBIDDEN", "Not your session", status=403)
    d = dict(row)
    d["session_id"] = str(d["session_id"])
    d["user_id"] = str(d["user_id"])
    d["created_at"] = _iso(d.get("created_at"))
    d["updated_at"] = _iso(d.get("updated_at"))
    return web.json_response({"ok": True, "data": d})
