"""sys_users queries compatible with Alembic 001-only or 001+002 schemas."""

from __future__ import annotations

from typing import Any

import asyncpg

_LOGIN_FULL = """
SELECT user_id, username, password_hash, role, status, plan_tier, email, nickname
FROM sys_users WHERE username = $1
"""
_LOGIN_MIN = """
SELECT user_id, username, password_hash, role, status
FROM sys_users WHERE username = $1
"""


async def fetch_user_for_login(conn: asyncpg.Connection, username: str) -> asyncpg.Record | None:
    try:
        return await conn.fetchrow(_LOGIN_FULL, username)
    except asyncpg.exceptions.UndefinedColumnError:
        return await conn.fetchrow(_LOGIN_MIN, username)


async def fetch_user_for_refresh(conn: asyncpg.Connection, user_id: str) -> asyncpg.Record | None:
    try:
        return await conn.fetchrow(
            "SELECT username, role, plan_tier FROM sys_users WHERE user_id = $1::uuid",
            user_id,
        )
    except asyncpg.exceptions.UndefinedColumnError:
        return await conn.fetchrow(
            "SELECT username, role FROM sys_users WHERE user_id = $1::uuid",
            user_id,
        )


def row_plan_tier(row: Any, *, normalize_plan_tier: Any) -> str:
    if "plan_tier" not in row or row["plan_tier"] is None:
        return normalize_plan_tier("free")
    return normalize_plan_tier(str(row["plan_tier"]))


def row_email(row: Any) -> Any:
    return row["email"] if "email" in row else None


def row_nickname(row: Any) -> Any:
    return row["nickname"] if "nickname" in row else None


_LIST_FULL = """
SELECT user_id::text AS user_id, username, role, status, email, nickname, plan_tier,
       created_at, updated_at, last_login_at
FROM sys_users
ORDER BY created_at DESC
LIMIT $1 OFFSET $2
"""
_LIST_MIN = """
SELECT user_id::text AS user_id, username, role, status,
       created_at, updated_at, last_login_at
FROM sys_users
ORDER BY created_at DESC
LIMIT $1 OFFSET $2
"""


async def fetch_users_list_page(
    conn: asyncpg.Connection,
    *,
    limit: int,
    offset: int,
) -> list[asyncpg.Record]:
    try:
        return list(await conn.fetch(_LIST_FULL, limit, offset))
    except asyncpg.exceptions.UndefinedColumnError:
        return list(await conn.fetch(_LIST_MIN, limit, offset))
