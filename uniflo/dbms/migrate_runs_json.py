"""Import legacy JSON RunRecord rows into dbms_chat_runs (idempotent via source_run_id)."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from pathlib import Path

import asyncpg
from loguru import logger

from uniflo.runs.models import RunRecord


def _parse_ts(value: str) -> datetime | None:
    try:
        s = (value or "").replace("Z", "+00:00")
        return datetime.fromisoformat(s)
    except Exception:
        return None


def _duration_ms(created: str, updated: str) -> int:
    a = _parse_ts(created)
    b = _parse_ts(updated)
    if a is None or b is None:
        return 0
    return max(0, int((b - a).total_seconds() * 1000))


def _map_status(s: str) -> str:
    m = {"succeeded": "success", "failed": "failed", "running": "running", "created": "created"}
    return m.get(s, "success")


async def import_runs_from_json(
    pool: asyncpg.Pool,
    *,
    user_id: str,
    runs_path: Path,
    dry_run: bool,
    batch_size: int,
) -> tuple[int, int, int]:
    """Returns (session_created_0_or_1, would_insert_or_inserted, skipped_existing)."""
    raw = json.loads(runs_path.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        raise ValueError("runs.json must be a JSON array")
    records = [RunRecord.from_dict(x) for x in raw if isinstance(x, dict)]

    ext_key: str
    async with pool.acquire() as conn:
        row = await conn.fetchrow("SELECT user_id::text AS uid, user_id FROM sys_users WHERE username = $1", user_id)
        if not row:
            raise ValueError(f"User not found: {user_id!r}")
        uid = row["user_id"]
        ext_key = f"json_import:{row['uid']}"
        sess = await conn.fetchrow(
            "SELECT session_id FROM dbms_chat_sessions WHERE user_id = $1 AND external_session_key = $2",
            uid,
            ext_key,
        )

    session_id = sess["session_id"] if sess else None
    session_would_create = 0 if session_id else 1

    async with pool.acquire() as conn:
        existing_ids = set()
        for rec in records:
            ex = await conn.fetchval("SELECT 1 FROM dbms_chat_runs WHERE source_run_id = $1", rec.id)
            if ex:
                existing_ids.add(rec.id)

    skipped = len(existing_ids)
    to_import = [r for r in records if r.id not in existing_ids]

    if dry_run:
        return (session_would_create, len(to_import), skipped)

    async with pool.acquire() as conn:
        async with conn.transaction():
            if session_id is None:
                session_id = await conn.fetchval(
                    """
                    INSERT INTO dbms_chat_sessions (user_id, title, model, external_session_key)
                    VALUES ($1, 'JSON import', 'import', $2)
                    RETURNING session_id
                    """,
                    uid,
                    ext_key,
                )

    inserted = 0
    bs = max(1, batch_size)
    for i in range(0, len(to_import), bs):
        chunk = to_import[i : i + bs]
        async with pool.acquire() as conn:
            async with conn.transaction():
                for rec in chunk:
                    await conn.execute(
                        """
                        INSERT INTO dbms_chat_runs (
                            session_id, user_id, request_preview, response_preview,
                            prompt_tokens, completion_tokens, duration_ms, status, source_run_id
                        )
                        VALUES ($1, $2, $3, $4, 0, 0, $5, $6, $7)
                        ON CONFLICT (source_run_id) DO NOTHING
                        """,
                        session_id,
                        uid,
                        (rec.input or "")[:2000],
                        ((rec.output or "") if (rec.output or "").strip() else (rec.error or ""))[:2000],
                        _duration_ms(rec.created_at, rec.updated_at),
                        _map_status(rec.status),
                        rec.id,
                    )
                    row = await conn.fetchrow(
                        "SELECT run_id FROM dbms_chat_runs WHERE source_run_id = $1",
                        rec.id,
                    )
                    if row:
                        inserted += 1
        logger.info("dbms-migrate-data: processed {} runs", min(i + bs, len(to_import)))

    return (session_would_create, inserted, skipped)


def run_import_sync(
    dsn: str,
    *,
    user_id: str,
    runs_path: Path,
    dry_run: bool,
    batch_size: int,
) -> tuple[int, int, int]:
    async def _go() -> tuple[int, int, int]:
        pool = await asyncpg.create_pool(dsn, min_size=1, max_size=2)
        try:
            return await import_runs_from_json(
                pool, user_id=user_id, runs_path=runs_path, dry_run=dry_run, batch_size=batch_size
            )
        finally:
            await pool.close()

    return asyncio.run(_go())
