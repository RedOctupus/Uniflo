"""Sampled async audit queue for /api/dbms requests (resource_access_logs)."""

from __future__ import annotations

import asyncio
import random
import uuid
from typing import Any

from aiohttp import web
from loguru import logger


def _client_ip(request: web.Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote or ""


async def _audit_worker(app: web.Application) -> None:
    pool = app.get("dbms_pool")
    q: asyncio.Queue[dict[str, Any]] = app["dbms_audit_queue"]
    if pool is None:
        return
    while True:
        item = await q.get()
        try:
            uid = item.get("user_id")
            uuid_val = uuid.UUID(str(uid)) if uid else None
            async with pool.acquire() as conn:
                await conn.execute(
                    """
                    INSERT INTO dbms_resource_access_logs (
                        user_id, username, resource_type, resource_path,
                        access_action, access_result, ip_address
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    """,
                    uuid_val,
                    item.get("username"),
                    "dbms_api",
                    str(item.get("path", ""))[:2048],
                    str(item.get("method", ""))[:16],
                    str(item.get("result", ""))[:32],
                    item.get("ip"),
                )
        except Exception:
            logger.exception("dbms audit insert failed")
        finally:
            q.task_done()


def start_dbms_audit_worker(app: web.Application) -> None:
    rt = app.get("runtime_config")
    if rt is None or not rt.dbms.enabled or not rt.dbms.audit_dbms_requests:
        return
    if app.get("dbms_audit_task"):
        return
    app["dbms_audit_queue"] = asyncio.Queue(maxsize=5000)
    app["dbms_audit_task"] = asyncio.create_task(_audit_worker(app), name="dbms_audit_worker")


async def stop_dbms_audit_worker(app: web.Application) -> None:
    t = app.pop("dbms_audit_task", None)
    if t is not None:
        t.cancel()
        try:
            await t
        except asyncio.CancelledError:
            pass


@web.middleware
async def dbms_request_audit_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
    rt = request.app.get("runtime_config")
    if rt is None or not rt.dbms.enabled or not rt.dbms.audit_dbms_requests:
        return await handler(request)
    if not request.path.startswith("/api/dbms"):
        return await handler(request)
    if request.method == "OPTIONS":
        return await handler(request)
    q = request.app.get("dbms_audit_queue")
    if q is None:
        return await handler(request)
    resp = await handler(request)
    try:
        if random.random() > float(rt.dbms.audit_dbms_sample_rate):
            return resp
        user = request.get("dbms_user") or {}
        uid = user.get("sub")
        item = {
            "user_id": uid,
            "username": user.get("username"),
            "path": request.path,
            "method": request.method,
            "result": "ok" if getattr(resp, "status", 200) < 400 else "error",
            "ip": _client_ip(request) or None,
        }
        try:
            q.put_nowait(item)
        except asyncio.QueueFull:
            logger.warning("dbms audit queue full, dropping event")
    except Exception:
        logger.exception("dbms_request_audit_middleware post-handler failed")
    return resp


@web.middleware
async def workspace_write_admin_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
    rt = request.app.get("runtime_config")
    if rt is None or not rt.dbms.enabled or not rt.dbms.workspace_write_requires_admin:
        return await handler(request)
    path = request.path
    if not path.startswith("/api/workspace"):
        return await handler(request)
    if request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return await handler(request)
    from uniflo.dbms.auth import get_dbms_user_from_token

    user = get_dbms_user_from_token(request)
    if not user or str(user.get("role", "")) != "admin":
        return web.json_response(
            {"ok": False, "error": {"code": "FORBIDDEN", "message": "Workspace writes require admin"}},
            status=403,
        )
    return await handler(request)
