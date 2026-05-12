"""Persist API chat completions to PostgreSQL (dbms_chat_sessions / dbms_chat_runs)."""

from __future__ import annotations

import uuid
from typing import Any

from loguru import logger


def _preview(text: str, max_len: int = 2000) -> str:
    t = (text or "").strip()
    if len(t) <= max_len:
        return t
    return t[: max_len - 3] + "..."


async def persist_chat_completion(
    pool: Any,
    *,
    user_id: uuid.UUID,
    external_session_key: str,
    model: str | None,
    request_text: str,
    response_text: str,
    duration_ms: int,
    status: str,
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
    source_run_id: str | None = None,
) -> None:
    """Best-effort insert; logs and swallows errors."""
    req = _preview(request_text)
    resp = _preview(response_text)
    try:
        async with pool.acquire() as conn:
            async with conn.transaction():
                row = await conn.fetchrow(
                    """
                    SELECT session_id FROM dbms_chat_sessions
                    WHERE user_id = $1 AND external_session_key = $2
                    """,
                    user_id,
                    external_session_key,
                )
                if row:
                    sid = row["session_id"]
                    await conn.execute(
                        """
                        UPDATE dbms_chat_sessions
                        SET updated_at = NOW(), model = COALESCE($2, model)
                        WHERE session_id = $1
                        """,
                        sid,
                        model,
                    )
                else:
                    sid = await conn.fetchval(
                        """
                        INSERT INTO dbms_chat_sessions (user_id, title, model, external_session_key)
                        VALUES ($1, $2, $3, $4)
                        RETURNING session_id
                        """,
                        user_id,
                        None,
                        model,
                        external_session_key,
                    )
                await conn.execute(
                    """
                    INSERT INTO dbms_chat_runs (
                        session_id, user_id, request_preview, response_preview,
                        prompt_tokens, completion_tokens, duration_ms, status, source_run_id
                    )
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                    ON CONFLICT (source_run_id) DO NOTHING
                    """,
                    sid,
                    user_id,
                    req,
                    resp,
                    prompt_tokens,
                    completion_tokens,
                    duration_ms,
                    status,
                    source_run_id,
                )
    except Exception:
        logger.exception("dbms chat persist failed user_id={}", user_id)
