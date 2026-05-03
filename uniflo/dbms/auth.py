"""DBMS JWT extraction and aiohttp middleware."""

from __future__ import annotations

from typing import Any

from aiohttp import web

from uniflo.dbms.jwt_utils import decode_access_token


def get_token_from_request(request: web.Request) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header[7:].strip() or None
    return None


def _runtime_config(request: web.Request) -> Any:
    return request.app.get("runtime_config")


def get_dbms_user_from_token(request: web.Request) -> dict[str, Any] | None:
    """Decode Bearer JWT using runtime DBMS config; returns None if missing/invalid."""
    cfg = _runtime_config(request)
    if cfg is None:
        return None
    token = get_token_from_request(request)
    if not token:
        return None
    payload = decode_access_token(token, cfg.dbms.jwt_secret)
    if not payload:
        return None
    return payload


@web.middleware
async def dbms_api_bearer_middleware(request: web.Request, handler: Any) -> web.StreamResponse:
    """Attach ``request['dbms_user']`` for ``/api/dbms/*`` when Bearer JWT is valid (except login POST)."""
    path = request.path
    if not path.startswith("/api/dbms"):
        return await handler(request)
    if request.method == "OPTIONS":
        return await handler(request)
    if path == "/api/dbms/auth/login" and request.method == "POST":
        return await handler(request)
    if path == "/api/dbms/auth/register" and request.method == "POST":
        return await handler(request)

    user = get_dbms_user_from_token(request)
    if user is not None:
        request["dbms_user"] = user
    return await handler(request)


def create_require_dbms_chat_middleware(require: bool) -> Any:
    """Require valid DBMS JWT for POST ``/v1/chat/completions`` when *require* is True."""

    @web.middleware
    async def _mw(request: web.Request, handler: Any) -> web.StreamResponse:
        if not require:
            return await handler(request)
        if request.path != "/v1/chat/completions" or request.method != "POST":
            return await handler(request)
        user = get_dbms_user_from_token(request)
        if not user:
            return web.json_response(
                {
                    "ok": False,
                    "error": {
                        "code": "UNAUTHORIZED",
                        "message": "DBMS authentication required for chat",
                    },
                },
                status=401,
            )
        request["dbms_user"] = user
        return await handler(request)

    return _mw
