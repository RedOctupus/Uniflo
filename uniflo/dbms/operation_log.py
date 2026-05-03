"""Write rows to dbms_operation_logs (best-effort)."""

from __future__ import annotations

import json
import uuid
from typing import Any

from loguru import logger


async def write_operation_log(
    pool: Any,
    *,
    user_id: str | None,
    username: str | None,
    operation: str,
    target_type: str | None = None,
    target_id: str | None = None,
    details: dict[str, Any] | None = None,
    ip_address: str | None = None,
) -> None:
    try:
        uid = uuid.UUID(user_id) if user_id else None
        payload = json.dumps(details) if details is not None else None
        async with pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO dbms_operation_logs (
                    user_id, username, operation, target_type, target_id, details, ip_address
                )
                VALUES ($1, $2, $3, $4, $5, CAST($6 AS jsonb), $7)
                """,
                uid,
                username,
                operation,
                target_type,
                target_id,
                payload,
                ip_address,
            )
    except Exception:
        logger.exception("write_operation_log failed")
