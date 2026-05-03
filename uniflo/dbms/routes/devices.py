"""DBMS storage_devices CRUD."""

from __future__ import annotations

import uuid
from typing import Any

from aiohttp import web

from uniflo.dbms.plan_devices import allowed_device_types_for

from ._shared import json_error, pool, require_admin


def _serialize_device_row(r: Any) -> dict[str, Any]:
    d = dict(r)
    d["device_id"] = str(d.get("device_id", ""))
    d["owner_user_id"] = str(d.get("owner_user_id", ""))
    for key in ("created_at", "updated_at"):
        v = d.get(key)
        if hasattr(v, "isoformat"):
            d[key] = v.isoformat()
    return d


async def list_devices_handler(request: web.Request) -> web.Response:
    user = request.get("dbms_user")
    if not user:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    role = str(user.get("role", ""))
    uid = str(user.get("sub", ""))
    pl = pool(request)
    async with pl.acquire() as conn:
        if role == "admin":
            rows = await conn.fetch(
                """
                SELECT device_id, owner_user_id, device_type, device_name, mount_path, is_shared,
                       created_at, updated_at
                FROM storage_devices
                ORDER BY created_at DESC
                LIMIT 500
                """
            )
        else:
            rows = await conn.fetch(
                """
                SELECT device_id, owner_user_id, device_type, device_name, mount_path, is_shared,
                       created_at, updated_at
                FROM storage_devices
                WHERE owner_user_id = $1::uuid
                ORDER BY created_at DESC
                """,
                uid,
            )
    return web.json_response({"ok": True, "data": {"items": [_serialize_device_row(r) for r in rows]}})


async def create_device_handler(request: web.Request) -> web.Response:
    user = request.get("dbms_user")
    if not user:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    uid = str(user.get("sub", ""))
    role = str(user.get("role", ""))
    plan_tier = str(user.get("plan_tier", "free"))
    try:
        body = await request.json()
    except Exception:
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    if not isinstance(body, dict):
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    device_type = str(body.get("device_type", "")).strip().lower()
    device_name = str(body.get("device_name", "")).strip()[:128]
    mount_path = str(body.get("mount_path", "")).strip()
    is_shared = bool(body.get("is_shared", False))
    owner_raw = body.get("owner_user_id")
    if not device_type or not device_name or not mount_path:
        return json_error("MISSING_FIELDS", "device_type, device_name, mount_path required", status=400)

    allowed = allowed_device_types_for(role=role, plan_tier=plan_tier)
    if device_type not in allowed:
        return json_error("FORBIDDEN", f"device_type not allowed for your plan (allowed: {sorted(allowed)})", status=403)

    owner_id = uid
    if role == "admin" and owner_raw:
        try:
            owner_id = str(uuid.UUID(str(owner_raw).strip()))
        except ValueError:
            return json_error("BAD_REQUEST", "Invalid owner_user_id", status=400)

    pl = pool(request)
    try:
        async with pl.acquire() as conn:
            did = await conn.fetchval(
                """
                INSERT INTO storage_devices (owner_user_id, device_type, device_name, mount_path, is_shared)
                VALUES ($1::uuid, $2, $3, $4, $5)
                RETURNING device_id
                """,
                owner_id,
                device_type,
                device_name,
                mount_path,
                is_shared,
            )
    except Exception:
        return json_error("BAD_REQUEST", "Invalid owner or payload", status=400)

    return web.json_response({"ok": True, "data": {"device_id": str(did)}})


async def patch_device_handler(request: web.Request) -> web.Response:
    user = request.get("dbms_user")
    if not user:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    did = (request.match_info.get("device_id") or "").strip()
    if not did:
        return json_error("NOT_FOUND", "Missing device_id", status=404)
    try:
        uuid.UUID(did)
    except ValueError:
        return json_error("BAD_REQUEST", "Invalid device_id", status=400)
    try:
        body = await request.json()
    except Exception:
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)
    if not isinstance(body, dict):
        return json_error("BAD_REQUEST", "Invalid JSON", status=400)

    pl = pool(request)
    role = str(user.get("role", ""))
    uid = str(user.get("sub", ""))
    plan_tier = str(user.get("plan_tier", "free"))
    async with pl.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT owner_user_id, device_type FROM storage_devices WHERE device_id = $1::uuid",
            did,
        )
        if not row:
            return json_error("NOT_FOUND", "Device not found", status=404)
        owner = str(row["owner_user_id"])
        if role != "admin" and owner != uid:
            return json_error("FORBIDDEN", "Not your device", status=403)

        new_type = body.get("device_type")
        if isinstance(new_type, str) and new_type.strip():
            device_type = new_type.strip().lower()
            eff_role = "admin" if role == "admin" else "user"
            eff_plan = plan_tier if eff_role != "admin" else "ultra"
            allowed = allowed_device_types_for(role=eff_role, plan_tier=eff_plan)
            if role != "admin" and device_type not in allowed:
                return json_error("FORBIDDEN", "device_type not allowed", status=403)
            await conn.execute(
                "UPDATE storage_devices SET device_type = $1, updated_at = NOW() WHERE device_id = $2::uuid",
                device_type,
                did,
            )
        if "device_name" in body and isinstance(body["device_name"], str):
            await conn.execute(
                "UPDATE storage_devices SET device_name = $1, updated_at = NOW() WHERE device_id = $2::uuid",
                body["device_name"].strip()[:128],
                did,
            )
        if "mount_path" in body and isinstance(body["mount_path"], str):
            await conn.execute(
                "UPDATE storage_devices SET mount_path = $1, updated_at = NOW() WHERE device_id = $2::uuid",
                body["mount_path"].strip(),
                did,
            )
        if "is_shared" in body and isinstance(body["is_shared"], bool):
            await conn.execute(
                "UPDATE storage_devices SET is_shared = $1, updated_at = NOW() WHERE device_id = $2::uuid",
                body["is_shared"],
                did,
            )
        out = await conn.fetchrow(
            """
            SELECT device_id, owner_user_id, device_type, device_name, mount_path, is_shared, created_at, updated_at
            FROM storage_devices WHERE device_id = $1::uuid
            """,
            did,
        )
    return web.json_response({"ok": True, "data": _serialize_device_row(out)})


async def delete_device_handler(request: web.Request) -> web.Response:
    user = request.get("dbms_user")
    if not user:
        return json_error("UNAUTHORIZED", "Not authenticated", status=401)
    did = (request.match_info.get("device_id") or "").strip()
    if not did:
        return json_error("NOT_FOUND", "Missing device_id", status=404)
    try:
        uuid.UUID(did)
    except ValueError:
        return json_error("BAD_REQUEST", "Invalid device_id", status=400)
    pl = pool(request)
    role = str(user.get("role", ""))
    uid = str(user.get("sub", ""))
    async with pl.acquire() as conn:
        row = await conn.fetchrow(
            "SELECT owner_user_id FROM storage_devices WHERE device_id = $1::uuid",
            did,
        )
        if not row:
            return json_error("NOT_FOUND", "Device not found", status=404)
        if role != "admin" and str(row["owner_user_id"]) != uid:
            return json_error("FORBIDDEN", "Not your device", status=403)
        await conn.execute("DELETE FROM storage_devices WHERE device_id = $1::uuid", did)
    return web.json_response({"ok": True, "data": {"deleted": True}})
