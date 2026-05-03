"""DBMS audit: login logs, operation logs, resource access logs."""

from __future__ import annotations

from typing import Any

from aiohttp import web

from uniflo.dbms.audit import get_login_logs

from ._shared import json_error, pool, require_admin


async def login_logs_handler(request: web.Request) -> web.Response:
    user_info = request.get("dbms_user")
    if not user_info:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    if str(user_info.get("role", "")) != "admin":
        return json_error("FORBIDDEN", "Admin only", status=403)
    try:
        page = int(request.query.get("page", "1"))
        size = int(request.query.get("size", "20"))
    except (TypeError, ValueError):
        page, size = 1, 20
    username_filter = request.query.get("username")
    if username_filter is not None:
        username_filter = str(username_filter).strip() or None
    if page < 1:
        page = 1
    if size < 1 or size > 100:
        size = 20
    pl = pool(request)
    result = await get_login_logs(pl, page=page, size=size, username_filter=username_filter)
    return web.json_response({"ok": True, "data": result})


def _iso_row(d: dict[str, Any]) -> dict[str, Any]:
    for key in list(d.keys()):
        v = d.get(key)
        if hasattr(v, "isoformat"):
            d[key] = v.isoformat()
    return d


async def operation_logs_handler(request: web.Request) -> web.Response:
    err = require_admin(request)
    if err is not None:
        return err
    try:
        page = int(request.query.get("page", "1"))
        size = int(request.query.get("size", "50"))
    except (TypeError, ValueError):
        page, size = 1, 50
    if page < 1:
        page = 1
    if size < 1 or size > 200:
        size = 50
    offset = (page - 1) * size
    pl = pool(request)
    async with pl.acquire() as conn:
        total = await conn.fetchval("SELECT COUNT(*) FROM dbms_operation_logs")
        rows = await conn.fetch(
            """
            SELECT log_id, user_id::text AS user_id, username, operation, target_type, target_id,
                   details, ip_address, created_at
            FROM dbms_operation_logs
            ORDER BY log_id DESC
            LIMIT $1 OFFSET $2
            """,
            size,
            offset,
        )
    items = [_iso_row(dict(r)) for r in rows]
    return web.json_response(
        {"ok": True, "data": {"items": items, "total": int(total or 0), "page": page, "size": size}}
    )


async def resource_access_logs_handler(request: web.Request) -> web.Response:
    err = require_admin(request)
    if err is not None:
        return err
    try:
        page = int(request.query.get("page", "1"))
        size = int(request.query.get("size", "50"))
    except (TypeError, ValueError):
        page, size = 1, 50
    if page < 1:
        page = 1
    if size < 1 or size > 200:
        size = 50
    offset = (page - 1) * size
    pl = pool(request)
    async with pl.acquire() as conn:
        total = await conn.fetchval("SELECT COUNT(*) FROM dbms_resource_access_logs")
        rows = await conn.fetch(
            """
            SELECT log_id, user_id::text AS user_id, username, resource_type, resource_path,
                   access_action, access_result, ip_address, created_at
            FROM dbms_resource_access_logs
            ORDER BY log_id DESC
            LIMIT $1 OFFSET $2
            """,
            size,
            offset,
        )
    items = [_iso_row(dict(r)) for r in rows]
    return web.json_response(
        {"ok": True, "data": {"items": items, "total": int(total or 0), "page": page, "size": size}}
    )
