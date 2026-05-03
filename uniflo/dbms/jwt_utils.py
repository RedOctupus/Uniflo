"""JWT create/verify for DBMS sessions."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt


def create_access_token(
    user_id: str,
    username: str,
    role: str,
    *,
    secret: str,
    expire_seconds: int,
    plan_tier: str = "free",
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": user_id,
        "username": username,
        "role": role,
        "plan_tier": plan_tier,
        "iat": now,
        "exp": now + timedelta(seconds=expire_seconds),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_access_token(token: str, secret: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.InvalidTokenError:
        return None
