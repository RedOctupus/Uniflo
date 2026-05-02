"""HTTP handlers for the user-level asset library."""

from __future__ import annotations

import json
from typing import Any

from aiohttp import web

from uniflo.assets.service import AssetLibraryService


def _error_json(status: int, message: str, err_type: str = "invalid_request_error") -> web.Response:
    return web.json_response(
        {"error": {"message": message, "type": err_type, "code": status}},
        status=status,
    )


def _asset_service(request: web.Request) -> AssetLibraryService:
    return request.app["asset_library_service"]


def _bool_query(request: web.Request, name: str, default: bool = False) -> bool:
    raw = request.query.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _bool_value(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    return bool(value)


def _int_query(request: web.Request, name: str, default: int, *, minimum: int = 0, maximum: int = 1000) -> int:
    raw = request.query.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(minimum, min(maximum, value))


def _parse_tags(value: Any) -> list[str] | str | None:
    if value is None:
        return None
    if isinstance(value, list):
        return [str(item) for item in value]
    return str(value)


def _int_value(value: Any, default: int, *, minimum: int = 0, maximum: int = 1000) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    return max(minimum, min(maximum, parsed))


async def _json_body(request: web.Request) -> dict[str, Any] | web.Response:
    try:
        body = await request.json()
    except Exception:
        return _error_json(400, "Invalid JSON body")
    if not isinstance(body, dict):
        return _error_json(400, "JSON body must be an object")
    return body


async def _multipart_upload(request: web.Request) -> tuple[list[tuple[str, bytes]], dict[str, str]] | web.Response:
    try:
        reader = await request.multipart()
    except Exception:
        return _error_json(400, "Expected multipart/form-data")
    files: list[tuple[str, bytes]] = []
    fields: dict[str, str] = {}
    while True:
        part = await reader.next()
        if part is None:
            break
        if part.name in {"files", "file"}:
            filename = part.filename or "upload.bin"
            files.append((filename, await part.read()))
        elif part.name:
            fields[part.name] = (await part.read()).decode("utf-8")
    if not files:
        return _error_json(400, "No files uploaded")
    return files, fields


def _field_json_or_text(fields: dict[str, str], name: str) -> Any:
    raw = fields.get(name)
    if raw is None:
        return None
    stripped = raw.strip()
    if not stripped:
        return ""
    if stripped[0:1] in {"[", "{"}:
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            return raw
    return raw


async def handle_create_asset(request: web.Request) -> web.Response:
    parsed = await _multipart_upload(request)
    if isinstance(parsed, web.Response):
        return parsed
    files, fields = parsed
    service = _asset_service(request)
    created = []
    try:
        for filename, data in files:
            record = service.ingest_bytes(
                filename=filename,
                data=data,
                tags=_parse_tags(_field_json_or_text(fields, "tags")),
                category=fields.get("category") or None,
                source=fields.get("source") or None,
                notes=fields.get("notes") or None,
                display_name=fields.get("display_name") or None,
            )
            created.append(record.to_dict())
    except ValueError as exc:
        return _error_json(400, str(exc))
    return web.json_response({"data": created}, status=201)


async def handle_list_assets(request: web.Request) -> web.Response:
    service = _asset_service(request)
    include_archived = _bool_query(request, "include_archived")
    include_deleted = _bool_query(request, "include_deleted")
    limit = _int_query(request, "limit", 100, minimum=0)
    offset = _int_query(request, "offset", 0, minimum=0, maximum=100000)
    records = [
        item.to_dict()
        for item in service.list_records(
            include_archived=include_archived,
            include_deleted=include_deleted,
        )
    ]
    total = len(records)
    data = records[offset:] if limit <= 0 else records[offset : offset + limit]
    return web.json_response({"data": data, "total": total, "limit": limit, "offset": offset})


async def handle_search_assets(request: web.Request) -> web.Response:
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    service = _asset_service(request)
    data = service.search(
        query=body.get("query") if isinstance(body.get("query"), str) else None,
        tags=_parse_tags(body.get("tags")),
        category=body.get("category") if isinstance(body.get("category"), str) else None,
        include_archived=_bool_value(body.get("include_archived"), False),
        include_deleted=_bool_value(body.get("include_deleted"), False),
        limit=_int_value(body.get("limit"), 20, minimum=0, maximum=200),
        offset=_int_value(body.get("offset"), 0, minimum=0, maximum=100000),
    )
    return web.json_response({"data": data, "total": len(data)})


async def handle_get_asset(request: web.Request) -> web.Response:
    try:
        return web.json_response(_asset_service(request).get_payload(request.match_info["asset_id"]))
    except KeyError:
        return _error_json(404, f"Asset not found: {request.match_info['asset_id']}")


async def handle_get_asset_content(request: web.Request) -> web.Response:
    try:
        content = _asset_service(request).get_content(request.match_info["asset_id"])
    except KeyError:
        return _error_json(404, f"Asset not found: {request.match_info['asset_id']}")
    return web.json_response({"asset_id": request.match_info["asset_id"], "content": content})


async def handle_download_asset(request: web.Request) -> web.StreamResponse:
    try:
        path = _asset_service(request).get_download_path(request.match_info["asset_id"])
    except KeyError:
        return _error_json(404, f"Asset not found: {request.match_info['asset_id']}")
    except FileNotFoundError:
        return _error_json(404, f"Asset file not found: {request.match_info['asset_id']}")
    return web.FileResponse(path)


async def handle_patch_asset(request: web.Request) -> web.Response:
    body = await _json_body(request)
    if isinstance(body, web.Response):
        return body
    try:
        record = _asset_service(request).update_metadata(
            request.match_info["asset_id"],
            tags=_parse_tags(body.get("tags")) if "tags" in body else None,
            category=body.get("category") if "category" in body else None,
            source=body.get("source") if "source" in body else None,
            notes=body.get("notes") if "notes" in body else None,
            display_name=body.get("display_name") if "display_name" in body else None,
        )
    except KeyError:
        return _error_json(404, f"Asset not found: {request.match_info['asset_id']}")
    return web.json_response(record.to_dict())


async def handle_replace_asset_file(request: web.Request) -> web.Response:
    parsed = await _multipart_upload(request)
    if isinstance(parsed, web.Response):
        return parsed
    files, _fields = parsed
    filename, data = files[0]
    try:
        record = _asset_service(request).replace_file(
            request.match_info["asset_id"],
            filename=filename,
            data=data,
        )
    except KeyError:
        return _error_json(404, f"Asset not found: {request.match_info['asset_id']}")
    except ValueError as exc:
        return _error_json(400, str(exc))
    return web.json_response(record.to_dict())


async def handle_archive_asset(request: web.Request) -> web.Response:
    try:
        record = _asset_service(request).archive(request.match_info["asset_id"])
    except KeyError:
        return _error_json(404, f"Asset not found: {request.match_info['asset_id']}")
    return web.json_response(record.to_dict())


async def handle_unarchive_asset(request: web.Request) -> web.Response:
    try:
        record = _asset_service(request).unarchive(request.match_info["asset_id"])
    except KeyError:
        return _error_json(404, f"Asset not found: {request.match_info['asset_id']}")
    return web.json_response(record.to_dict())


async def handle_delete_asset(request: web.Request) -> web.Response:
    try:
        record = _asset_service(request).soft_delete(request.match_info["asset_id"])
    except KeyError:
        return _error_json(404, f"Asset not found: {request.match_info['asset_id']}")
    return web.json_response(record.to_dict())


async def handle_purge_assets(request: web.Request) -> web.Response:
    purged = _asset_service(request).purge_deleted()
    return web.json_response({"data": purged, "total": len(purged)})


async def handle_reconcile_assets(request: web.Request) -> web.Response:
    result = _asset_service(request).reconcile()
    return web.json_response(result)


async def handle_asset_changelog(request: web.Request) -> web.Response:
    service = _asset_service(request)
    data = service.read_changelog(
        asset_id=request.query.get("asset_id") or None,
        limit=_int_query(request, "limit", 100, minimum=0),
        offset=_int_query(request, "offset", 0, minimum=0, maximum=100000),
    )
    return web.json_response({"data": data, "total": len(data)})


def register_asset_routes(app: web.Application) -> None:
    """Register user-level asset library routes on an aiohttp app."""
    app.router.add_post("/api/assets/library", handle_create_asset)
    app.router.add_get("/api/assets/library", handle_list_assets)
    app.router.add_post("/api/assets/library/search", handle_search_assets)
    app.router.add_post("/api/assets/library/reconcile", handle_reconcile_assets)
    app.router.add_post("/api/assets/library/purge", handle_purge_assets)
    app.router.add_get("/api/assets/library/changelog", handle_asset_changelog)
    app.router.add_get("/api/assets/library/{asset_id}/content", handle_get_asset_content)
    app.router.add_get("/api/assets/library/{asset_id}/download", handle_download_asset)
    app.router.add_put("/api/assets/library/{asset_id}/file", handle_replace_asset_file)
    app.router.add_post("/api/assets/library/{asset_id}/archive", handle_archive_asset)
    app.router.add_post("/api/assets/library/{asset_id}/unarchive", handle_unarchive_asset)
    app.router.add_delete("/api/assets/library/{asset_id}", handle_delete_asset)
    app.router.add_patch("/api/assets/library/{asset_id}", handle_patch_asset)
    app.router.add_get("/api/assets/library/{asset_id}", handle_get_asset)
