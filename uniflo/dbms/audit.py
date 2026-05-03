"""Login audit writes and paginated reads."""

from __future__ import annotations

from typing import Any

import asyncpg


async def write_login_log(
    pool: asyncpg.Pool,
    *,
    username: str,
    login_status: str,
    ip: str | None,
    fail_reason: str | None = None,
    user_agent: str | None = None,
) -> None:
    async with pool.acquire() as conn:
        await conn.execute(
            """
            INSERT INTO sys_login_logs (username, login_status, fail_reason, ip_address, user_agent)
            VALUES ($1, $2, $3, $4, $5)
            """,
            username,
            login_status,
            fail_reason,
            ip,
            user_agent,
        )


async def get_login_logs(
    pool: asyncpg.Pool,
    *,
    page: int,
    size: int,
    username_filter: str | None = None,
) -> dict[str, Any]:
    offset = (page - 1) * size
    if username_filter:
        pattern = f"%{username_filter}%"
        query = """
            SELECT log_id, username, login_status, fail_reason, ip_address, user_agent, login_time
            FROM sys_login_logs
            WHERE username ILIKE $1
            ORDER BY login_time DESC
            LIMIT $2 OFFSET $3
        """
        count_query = "SELECT COUNT(*) FROM sys_login_logs WHERE username ILIKE $1"
        async with pool.acquire() as conn:
            rows = await conn.fetch(query, pattern, size, offset)
            total = await conn.fetchval(count_query, pattern)
    else:
        query = """
            SELECT log_id, username, login_status, fail_reason, ip_address, user_agent, login_time
            FROM sys_login_logs
            ORDER BY login_time DESC
            LIMIT $1 OFFSET $2
        """
        count_query = "SELECT COUNT(*) FROM sys_login_logs"
        async with pool.acquire() as conn:
            rows = await conn.fetch(query, size, offset)
            total = await conn.fetchval(count_query)
    items: list[dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        if d.get("login_time") is not None:
            d["login_time"] = d["login_time"].isoformat()
        items.append(d)
    return {"items": items, "total": int(total or 0), "page": page, "size": size}
