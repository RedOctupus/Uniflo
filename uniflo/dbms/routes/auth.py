"""DBMS auth: login, logout, refresh, register."""

from __future__ import annotations

from typing import Any

import asyncpg
from aiohttp import web

from uniflo.dbms.auth import get_token_from_request
from uniflo.dbms.audit import write_login_log
from uniflo.dbms.hasher import hash_password, verify_password
from uniflo.dbms.jwt_utils import create_access_token, decode_access_token
from uniflo.dbms.operation_log import write_operation_log
from uniflo.dbms.user_sql import (
    fetch_user_for_login,
    fetch_user_for_refresh,
    row_email,
    row_nickname,
    row_plan_tier,
)

from ._shared import (
    client_ip,
    dbms_cfg,
    json_error,
    normalize_plan_tier,
    pool,
    validate_email_optional,
    validate_username,
)


async def login_handler(request: web.Request) -> web.Response:
    try:
        body = await request.json()
    except Exception:
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    if not isinstance(body, dict):
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    username = str(body.get("username", "")).strip()
    password = str(body.get("password", ""))
    if not username or not password:
        return json_error("MISSING_FIELDS", "Username and password required", status=400)

    cfg = dbms_cfg(request)
    pl = pool(request)
    ip = client_ip(request)
    ua = request.headers.get("User-Agent")

    limiter = request.app.get("dbms_login_limiter")
    if limiter is not None and cfg.login_rate_limit_per_minute > 0:
        lim_key = f"{ip or 'unknown'}|{username.lower()}"
        if not limiter.allow(lim_key):
            try:
                await write_login_log(
                    pl,
                    username=username,
                    login_status="failed",
                    ip=ip,
                    fail_reason="rate_limited",
                    user_agent=ua,
                )
            except Exception:
                pass
            return json_error("RATE_LIMITED", "Too many login attempts, try again later.", status=429)

    async with pl.acquire() as conn:
        row = await fetch_user_for_login(conn, username)
        if not row:
            await write_login_log(
                pl, username=username, login_status="failed", ip=ip, fail_reason="user_not_found", user_agent=ua
            )
            return json_error("INVALID_CREDENTIALS", "Invalid username or password", status=401)

        if str(row["status"]) != "active":
            await write_login_log(
                pl, username=username, login_status="failed", ip=ip, fail_reason="account_disabled", user_agent=ua
            )
            return json_error("ACCOUNT_DISABLED", "Account is disabled", status=403)

        if not verify_password(password, str(row["password_hash"])):
            await write_login_log(
                pl, username=username, login_status="failed", ip=ip, fail_reason="wrong_password", user_agent=ua
            )
            return json_error("INVALID_CREDENTIALS", "Invalid username or password", status=401)

        uid = str(row["user_id"])
        plan_tier = row_plan_tier(row, normalize_plan_tier=normalize_plan_tier)
        await conn.execute(
            "UPDATE sys_users SET last_login_at = NOW(), last_login_ip = $1 WHERE user_id = $2::uuid",
            ip or None,
            uid,
        )
        await write_login_log(pl, username=username, login_status="success", ip=ip, user_agent=ua)

    token = create_access_token(
        uid,
        str(row["username"]),
        str(row["role"]),
        secret=cfg.jwt_secret,
        expire_seconds=cfg.token_expire_seconds,
        plan_tier=plan_tier,
    )
    return web.json_response(
        {
            "ok": True,
            "data": {
                "token": token,
                "expires_in": cfg.token_expire_seconds,
                "user": {
                    "username": str(row["username"]),
                    "role": str(row["role"]),
                    "plan_tier": plan_tier,
                    "email": row_email(row),
                    "nickname": row_nickname(row),
                },
            },
        }
    )


async def logout_handler(request: web.Request) -> web.Response:
    return web.json_response({"ok": True, "data": {"message": "Logged out"}})


async def refresh_handler(request: web.Request) -> web.Response:
    cfg = dbms_cfg(request)
    token = get_token_from_request(request)
    if not token:
        return json_error("UNAUTHORIZED", "Missing bearer token", status=401)
    payload = decode_access_token(token, cfg.jwt_secret)
    if not payload:
        return json_error("UNAUTHORIZED", "Invalid or expired token", status=401)
    sub = str(payload.get("sub", ""))
    if not sub:
        return json_error("UNAUTHORIZED", "Invalid token payload", status=401)

    pl = pool(request)
    async with pl.acquire() as conn:
        row = await fetch_user_for_refresh(conn, sub)
    if not row:
        return json_error("UNAUTHORIZED", "User no longer exists", status=401)
    username = str(row["username"])
    role = str(row["role"])
    plan_tier = row_plan_tier(row, normalize_plan_tier=normalize_plan_tier)
    new_token = create_access_token(
        sub,
        username,
        role,
        secret=cfg.jwt_secret,
        expire_seconds=cfg.token_expire_seconds,
        plan_tier=plan_tier,
    )
    return web.json_response(
        {
            "ok": True,
            "data": {
                "token": new_token,
                "expires_in": cfg.token_expire_seconds,
                "user": {"username": username, "role": role, "plan_tier": plan_tier},
            },
        }
    )


async def register_handler(request: web.Request) -> web.Response:
    cfg = dbms_cfg(request)
    if not cfg.allow_public_registration:
        return json_error("FORBIDDEN", "Public registration is disabled", status=403)
    try:
        body = await request.json()
    except Exception:
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    if not isinstance(body, dict):
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    username = str(body.get("username", "")).strip()
    password = str(body.get("password", ""))
    email_raw = body.get("email")
    email = str(email_raw).strip() if email_raw is not None else None
    nickname_raw = body.get("nickname")
    nickname = str(nickname_raw).strip()[:128] if nickname_raw is not None else None
    if nickname == "":
        nickname = None

    err = validate_username(username)
    if err:
        return json_error("INVALID_USERNAME", err, status=400)
    if len(password) < 6:
        return json_error("INVALID_PASSWORD", "Password must be at least 6 characters", status=400)
    eerr = validate_email_optional(email)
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
                    VALUES ($1, $2, 'user', 'active', $3, $4, 'free')
                    """,
                    username,
                    pwd_hash,
                    email,
                    nickname,
                )
            except asyncpg.exceptions.UndefinedColumnError:
                await conn.execute(
                    """
                    INSERT INTO sys_users (username, password_hash, role, status)
                    VALUES ($1, $2, 'user', 'active')
                    """,
                    username,
                    pwd_hash,
                )
    except asyncpg.UniqueViolationError as exc:
        msg = str(exc).lower()
        if "email" in msg or "uq_sys_users_email" in msg:
            return json_error("DUPLICATE", "Email already registered", status=409)
        return json_error("DUPLICATE", "Username already exists", status=409)

    await write_operation_log(
        pl,
        user_id=None,
        username=username,
        operation="public_register",
        target_type="user",
        target_id=username,
        details={"ip": ip},
        ip_address=ip or None,
    )
    return web.json_response({"ok": True, "data": {"username": username, "role": "user", "plan_tier": "free"}})
