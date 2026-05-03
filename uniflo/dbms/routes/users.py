"""DBMS users: password change, list, create, status patch."""

from __future__ import annotations

from typing import Any

import asyncpg
from aiohttp import web

from uniflo.dbms.hasher import hash_password, verify_password
from uniflo.dbms.operation_log import write_operation_log
from uniflo.dbms.user_sql import fetch_users_list_page

from ._shared import (
    _ALLOWED_ROLES,
    _ALLOWED_STATUS,
    client_ip,
    json_error,
    normalize_plan_tier,
    pool,
    require_admin,
    validate_username,
)
from ._shared import validate_email_optional as _validate_email_optional


async def change_password_handler(request: web.Request) -> web.Response:
    user_info = request.get("dbms_user")
    if not user_info:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    try:
        body = await request.json()
    except Exception:
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    if not isinstance(body, dict):
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    old_pw = body.get("old_password")
    new_pw = body.get("new_password")
    if not isinstance(old_pw, str) or not isinstance(new_pw, str):
        return json_error("INVALID_PASSWORD", "old_password and new_password must be strings", status=400)
    if len(new_pw) < 6:
        return json_error("INVALID_PASSWORD", "New password must be at least 6 characters", status=400)

    username = str(user_info.get("username", ""))
    pl = pool(request)
    async with pl.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT password_hash FROM sys_users WHERE username = $1",
            username,
        )
        if not row or not verify_password(old_pw, str(row["password_hash"])):
            return json_error("INVALID_OLD_PASSWORD", "Old password is incorrect", status=400)
        new_hash = hash_password(new_pw)
        await conn.execute(
            "UPDATE sys_users SET password_hash = $1, updated_at = NOW() WHERE username = $2",
            new_hash,
            username,
        )
    return web.json_response({"ok": True, "data": {"message": "Password changed successfully"}})


async def list_users_handler(request: web.Request) -> web.Response:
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
        total = await conn.fetchval("SELECT COUNT(*) FROM sys_users")
        rows = await fetch_users_list_page(conn, limit=size, offset=offset)
    items: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        if "plan_tier" not in d:
            d["plan_tier"] = "free"
        if "email" not in d:
            d["email"] = None
        if "nickname" not in d:
            d["nickname"] = None
        for key in ("created_at", "updated_at", "last_login_at"):
            v = d.get(key)
            if hasattr(v, "isoformat"):
                d[key] = v.isoformat()
        items.append(d)
    return web.json_response(
        {"ok": True, "data": {"items": items, "total": int(total or 0), "page": page, "size": size}}
    )


async def create_user_handler(request: web.Request) -> web.Response:
    err = require_admin(request)
    if err is not None:
        return err
    actor = request.get("dbms_user") or {}
    try:
        body = await request.json()
    except Exception:
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    if not isinstance(body, dict):
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    username = str(body.get("username", "")).strip()
    password = str(body.get("password", ""))
    role = str(body.get("role", "user")).strip().lower()
    status = str(body.get("status", "active")).strip().lower()
    email_raw = body.get("email")
    email = str(email_raw).strip() if email_raw is not None else None
    nickname_raw = body.get("nickname")
    nickname = str(nickname_raw).strip()[:128] if nickname_raw is not None else None
    if nickname == "":
        nickname = None
    plan_tier = normalize_plan_tier(str(body.get("plan_tier", "free")))

    uerr = validate_username(username)
    if uerr:
        return json_error("INVALID_USERNAME", uerr, status=400)
    if len(password) < 6:
        return json_error("INVALID_PASSWORD", "Password must be at least 6 characters", status=400)
    if role not in _ALLOWED_ROLES:
        return json_error("INVALID_ROLE", "role must be admin or user", status=400)
    if status not in _ALLOWED_STATUS:
        return json_error("INVALID_STATUS", "status must be active or disabled", status=400)
    eerr = _validate_email_optional(email)
    if eerr:
        return json_error("INVALID_EMAIL", eerr, status=400)

    pl = pool(request)
    pwd_hash = hash_password(password)
    ip = client_ip(request)
    try:
        async with pl.acquire() as conn:
            try:
                await conn.execute(
                    """
                    INSERT INTO sys_users (username, password_hash, role, status, email, nickname, plan_tier)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    """,
                    username,
                    pwd_hash,
                    role,
                    status,
                    email,
                    nickname,
                    plan_tier,
                )
            except asyncpg.exceptions.UndefinedColumnError:
                if email or nickname or plan_tier != "free":
                    return json_error(
                        "SCHEMA_MISMATCH",
                        "Database is missing 002 profile columns; run `uniflo dbms-migrate` or omit email/nickname/plan_tier.",
                        status=503,
                    )
                await conn.execute(
                    """
                    INSERT INTO sys_users (username, password_hash, role, status)
                    VALUES ($1, $2, $3, $4)
                    """,
                    username,
                    pwd_hash,
                    role,
                    status,
                )
    except asyncpg.UniqueViolationError as exc:
        msg = str(exc).lower()
        if "email" in msg or "uq_sys_users_email" in msg:
            return json_error("DUPLICATE", "Email already exists", status=409)
        return json_error("DUPLICATE", "Username already exists", status=409)

    await write_operation_log(
        pl,
        user_id=str(actor.get("sub")),
        username=str(actor.get("username")),
        operation="admin_create_user",
        target_type="user",
        target_id=username,
        details={"role": role, "status": status, "plan_tier": plan_tier},
        ip_address=ip or None,
    )
    return web.json_response(
        {"ok": True, "data": {"username": username, "role": role, "status": status, "plan_tier": plan_tier}}
    )


async def patch_user_handler(request: web.Request) -> web.Response:
    err = require_admin(request)
    if err is not None:
        return err
    target = (request.match_info.get("username") or "").strip()
    if not target:
        return json_error("NOT_FOUND", "User not found", status=404)
    vu = validate_username(target)
    if vu:
        return json_error("INVALID_USERNAME", vu, status=400)
    actor = str((request.get("dbms_user") or {}).get("username", ""))
    try:
        body = await request.json()
    except Exception:
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    if not isinstance(body, dict):
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    new_status = body.get("status")
    if not isinstance(new_status, str):
        return json_error("MISSING_FIELDS", "status is required", status=400)
    new_status = new_status.strip().lower()
    if new_status not in _ALLOWED_STATUS:
        return json_error("INVALID_STATUS", "status must be active or disabled", status=400)

    if new_status == "disabled" and target == actor:
        return json_error("FORBIDDEN", "Cannot disable your own account", status=403)

    pl = pool(request)
    ip = client_ip(request)
    actor_payload = request.get("dbms_user") or {}
    async with pl.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT username, role, status FROM sys_users WHERE username = $1",
            target,
        )
        if not row:
            return json_error("NOT_FOUND", "User not found", status=404)
        if new_status == "disabled" and str(row["role"]) == "admin":
            others = await conn.fetchval(
                """
                SELECT COUNT(*) FROM sys_users
                WHERE role = 'admin' AND status = 'active' AND username <> $1
                """,
                target,
            )
            if int(others or 0) < 1:
                return json_error(
                    "FORBIDDEN",
                    "Cannot disable the last active admin",
                    status=403,
                )
        await conn.execute(
            "UPDATE sys_users SET status = $1, updated_at = NOW() WHERE username = $2",
            new_status,
            target,
        )
    await write_operation_log(
        pl,
        user_id=str(actor_payload.get("sub")),
        username=str(actor_payload.get("username")),
        operation="admin_patch_user_status",
        target_type="user",
        target_id=target,
        details={"status": new_status},
        ip_address=ip or None,
    )
    return web.json_response({"ok": True, "data": {"username": target, "status": new_status}})
