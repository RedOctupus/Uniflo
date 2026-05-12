"""Register ``/api/dbms/*`` routes."""

from __future__ import annotations

from aiohttp import web

from .audit import login_logs_handler, operation_logs_handler, resource_access_logs_handler
from .auth import login_handler, logout_handler, refresh_handler, register_handler
from .devices import create_device_handler, delete_device_handler, list_devices_handler, patch_device_handler
from .sessions_runs import (
    create_session_handler,
    get_session_handler,
    list_session_runs_handler,
    list_sessions_handler,
)
from .users import change_password_handler, create_user_handler, list_users_handler, patch_user_handler


def setup_dbms_routes(app: web.Application) -> None:
    app.router.add_post("/api/dbms/auth/login", login_handler)
    app.router.add_post("/api/dbms/auth/refresh", refresh_handler)
    app.router.add_post("/api/dbms/auth/logout", logout_handler)
    app.router.add_post("/api/dbms/auth/register", register_handler)
    app.router.add_post("/api/dbms/users/change-password", change_password_handler)
    app.router.add_get("/api/dbms/users", list_users_handler)
    app.router.add_post("/api/dbms/users", create_user_handler)
    app.router.add_patch("/api/dbms/users/{username}", patch_user_handler)
    app.router.add_get("/api/dbms/audit/login-logs", login_logs_handler)
    app.router.add_get("/api/dbms/audit/operation-logs", operation_logs_handler)
    app.router.add_get("/api/dbms/audit/resource-access-logs", resource_access_logs_handler)
    app.router.add_get("/api/dbms/devices", list_devices_handler)
    app.router.add_post("/api/dbms/devices", create_device_handler)
    app.router.add_patch("/api/dbms/devices/{device_id}", patch_device_handler)
    app.router.add_delete("/api/dbms/devices/{device_id}", delete_device_handler)
    app.router.add_get("/api/dbms/sessions", list_sessions_handler)
    app.router.add_post("/api/dbms/sessions", create_session_handler)
    app.router.add_get("/api/dbms/sessions/{session_id}", get_session_handler)
    app.router.add_get("/api/dbms/sessions/{session_id}/runs", list_session_runs_handler)
