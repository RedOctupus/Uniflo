"""asyncpg pool lifecycle for aiohttp."""

from __future__ import annotations

from aiohttp import web


async def init_dbms_pool(app: web.Application, dsn: str, *, min_size: int = 1, max_size: int = 10) -> None:
    import asyncpg

    pool = await asyncpg.create_pool(dsn, min_size=min_size, max_size=max_size)
    app["dbms_pool"] = pool


async def close_dbms_pool(app: web.Application) -> None:
    pool = app.get("dbms_pool")
    if pool is not None:
        await pool.close()
        app.pop("dbms_pool", None)
