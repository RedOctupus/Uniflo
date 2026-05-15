"""DBMS helpers and config wiring (no PostgreSQL required)."""

from __future__ import annotations

import json
import os
import warnings

import pytest
from aiohttp import web
from aiohttp.test_utils import make_mocked_request
from aiohttp.web_app import NotAppKeyWarning

from uniflo.api.server import create_app, handle_runtime_status
from uniflo.config.schema import Config
from uniflo.dbms.hasher import hash_password, verify_password
from uniflo.dbms.jwt_utils import create_access_token, decode_access_token


def test_dbms_password_roundtrip() -> None:
    h = hash_password("secret-one")
    assert verify_password("secret-one", h)
    assert not verify_password("wrong", h)


def test_dbms_jwt_roundtrip() -> None:
    tok = create_access_token(
        "user-uuid-1",
        "alice",
        "admin",
        secret="unit-test-secret-key-at-least-32-bytes-long!!",
        expire_seconds=3600,
        plan_tier="pro",
    )
    payload = decode_access_token(tok, "unit-test-secret-key-at-least-32-bytes-long!!")
    assert payload is not None
    assert payload["sub"] == "user-uuid-1"
    assert payload["username"] == "alice"
    assert payload["role"] == "admin"
    assert payload.get("plan_tier") == "pro"


def test_config_has_dbms_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in list(os.environ):
        if key.startswith("UNIFLO_DBMS__"):
            monkeypatch.delenv(key, raising=False)
    c = Config()
    assert c.dbms.enabled is False
    assert c.dbms.require_auth_for_chat is False
    assert c.dbms.ui_auth_scope == "off"
    assert c.dbms.chat_run_store == "json"
    assert c.dbms.workspace_write_requires_admin is False


def test_load_config_dbms_env_overrides_json_file(tmp_path, monkeypatch) -> None:
    """UNIFLO_DBMS__* must win over stale config.json (e.g. allow_public_registration)."""
    import json

    monkeypatch.setenv("UNIFLO_DBMS__ALLOW_PUBLIC_REGISTRATION", "true")
    cfg_path = tmp_path / "config.json"
    cfg_path.write_text(
        json.dumps({"dbms": {"allowPublicRegistration": False, "enabled": True}}, ensure_ascii=False),
        encoding="utf-8",
    )
    from uniflo.config.loader import load_config

    c = load_config(cfg_path)
    assert c.dbms.allow_public_registration is True
    assert c.dbms.enabled is True


def test_plan_device_types_admin_vs_user() -> None:
    from uniflo.dbms.plan_devices import allowed_device_types_for

    admin_types = allowed_device_types_for(role="admin", plan_tier="free")
    user_free = allowed_device_types_for(role="user", plan_tier="free")
    user_ultra = allowed_device_types_for(role="user", plan_tier="ultra")
    assert "local" in admin_types
    assert user_free == frozenset({"local"})
    assert "cloud" in user_ultra


@pytest.mark.asyncio
async def test_runtime_status_dbms_when_no_runtime_config(tmp_path) -> None:
    class _Loop:
        workspace = tmp_path
        _mcp_servers: dict = {}
        _mcp_connected = False
        restrict_to_workspace = False

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", NotAppKeyWarning)
        app = web.Application()
        app["agent_loop"] = _Loop()
        app["model_name"] = "m"
        app["workspace_root"] = tmp_path
        app["runtime_config"] = None
    req = make_mocked_request("GET", "/api/runtime/status", app=app)
    resp = await handle_runtime_status(req)
    assert resp.status == 200
    body = json.loads(resp.text)
    assert body["dbms"]["enabled"] is False
    assert body["dbms"]["ui_auth_scope"] == "off"
    assert body["dbms"]["allow_public_registration"] is False
    assert body["dbms"]["chat_run_store"] == "json"


@pytest.mark.asyncio
async def test_runtime_status_dbms_reflects_config(tmp_path) -> None:
    class _Loop:
        workspace = tmp_path
        _mcp_servers: dict = {}
        _mcp_connected = False
        restrict_to_workspace = False

    cfg = Config()
    cfg = cfg.model_copy(update={"dbms": cfg.dbms.model_copy(update={"enabled": True, "ui_auth_scope": "full"})})

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", NotAppKeyWarning)
        app = web.Application()
        app["agent_loop"] = _Loop()
        app["model_name"] = "m"
        app["workspace_root"] = tmp_path
        app["runtime_config"] = cfg
    req = make_mocked_request("GET", "/api/runtime/status", app=app)
    resp = await handle_runtime_status(req)
    body = json.loads(resp.text)
    assert body["dbms"]["enabled"] is True
    assert body["dbms"]["ui_auth_scope"] == "full"
    assert body["dbms"]["chat_run_store"] == "json"


def test_create_app_without_dbms_no_pool(tmp_path) -> None:
    class _Loop:
        workspace = tmp_path

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", NotAppKeyWarning)
        app = create_app(_Loop(), runtime_config=None)
    assert app.get("dbms_pool") is None
    assert app.get("runtime_config") is None
