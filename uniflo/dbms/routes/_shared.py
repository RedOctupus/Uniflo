"""Shared helpers for DBMS HTTP routes."""

from __future__ import annotations

import re
from typing import Any

from aiohttp import web

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{1,64}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_ALLOWED_ROLES = frozenset({"admin", "user"})
_ALLOWED_STATUS = frozenset({"active", "disabled"})
_PLAN_TIERS = frozenset({"free", "pro", "max", "ultra"})


def client_ip(request: web.Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote or ""


def dbms_cfg(request: web.Request) -> Any:
    rt = request.app.get("runtime_config")
    if rt is None:
        raise web.HTTPServiceUnavailable(text="DBMS not configured")
    return rt.dbms


def pool(request: web.Request) -> Any:
    p = request.app.get("dbms_pool")
    if p is None:
        raise web.HTTPServiceUnavailable(text="DBMS pool not available")
    return p


def json_error(code: str, message: str, *, status: int = 400) -> web.Response:
    return web.json_response({"ok": False, "error": {"code": code, "message": message}}, status=status)


def validate_username(username: str) -> str | None:
    if not _USERNAME_RE.match(username):
        return "Username must be 1–64 chars: letters, digits, underscore only"
    return None


def validate_email_optional(email: str | None) -> str | None:
    if email is None or email == "":
        return None
    e = email.strip()
    if len(e) > 255:
        return "Email too long"
    if not _EMAIL_RE.match(e):
        return "Invalid email format"
    return None


def normalize_plan_tier(value: str | None) -> str:
    t = (value or "free").strip().lower()
    return t if t in _PLAN_TIERS else "free"


def require_admin(request: web.Request) -> web.Response | None:
    user_info = request.get("dbms_user")
    if not user_info:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    if str(user_info.get("role", "")) != "admin":
        return json_error("FORBIDDEN", "Admin only", status=403)
    return None
