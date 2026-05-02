"""Agent tools for the user-level asset library."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from uniflo.agent.tools.base import Tool, tool_parameters
from uniflo.agent.tools.schema import (
    ArraySchema,
    BooleanSchema,
    IntegerSchema,
    StringSchema,
    tool_parameters_schema,
)
from uniflo.assets.media import mime_matches, provider_supported_media_mimes
from uniflo.assets.service import AssetLibraryService
from uniflo.utils.helpers import build_image_content_blocks, detect_image_mime


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


class _AssetTool(Tool):
    def __init__(self, service: AssetLibraryService | None = None) -> None:
        self._service = service or AssetLibraryService()


@tool_parameters(
    tool_parameters_schema(
        include_archived=BooleanSchema(
            description=(
                "Include archived/closed files. Use only when the user explicitly asks "
                "for archived, historical, closed, or older files."
            ),
            default=False,
        ),
        include_deleted=BooleanSchema(
            description="Include soft-deleted files. Use only for audit/recovery questions.",
            default=False,
        ),
        limit=IntegerSchema(50, description="Maximum records to return", minimum=0, maximum=500),
        offset=IntegerSchema(0, description="Records to skip", minimum=0, maximum=100000),
    )
)
class LibraryIndexTool(_AssetTool):
    """Return the lightweight active library index."""

    @property
    def name(self) -> str:
        return "library_index"

    @property
    def description(self) -> str:
        return (
            "Read the user's shared long-term library index. Defaults to active files only. "
            "Use this before broader library search when planning workflows."
        )

    @property
    def read_only(self) -> bool:
        return True

    async def execute(
        self,
        include_archived: bool = False,
        include_deleted: bool = False,
        limit: int = 50,
        offset: int = 0,
        **kwargs: Any,
    ) -> str:
        records = [
            self._service.get_payload(record.asset_id, include_absolute_paths=True)
            for record in self._service.list_records(
                include_archived=include_archived,
                include_deleted=include_deleted,
            )
        ]
        total = len(records)
        if offset < 0:
            offset = 0
        data = records[offset:] if limit <= 0 else records[offset : offset + limit]
        return _json({"data": data, "total": total, "limit": limit, "offset": offset})


@tool_parameters(
    tool_parameters_schema(
        query=StringSchema("Keyword to search in filenames, metadata, preview, and extracted text"),
        tags=ArraySchema(StringSchema("Tag"), description="All tags that must be present"),
        category=StringSchema("Category to match exactly"),
        include_archived=BooleanSchema(
            description=(
                "Include archived/closed files. Use only when the user explicitly asks "
                "for archived, historical, closed, or older files."
            ),
            default=False,
        ),
        include_deleted=BooleanSchema(
            description="Include soft-deleted files. Use only for audit/recovery questions.",
            default=False,
        ),
        limit=IntegerSchema(20, description="Maximum records to return", minimum=0, maximum=200),
        offset=IntegerSchema(0, description="Records to skip", minimum=0, maximum=100000),
    )
)
class LibrarySearchTool(_AssetTool):
    """Search library metadata and extracted text."""

    @property
    def name(self) -> str:
        return "library_search"

    @property
    def description(self) -> str:
        return (
            "Search the user's shared long-term library by filename, tags, category, notes, "
            "preview, and extracted text. Defaults to active files only."
        )

    @property
    def read_only(self) -> bool:
        return True

    async def execute(
        self,
        query: str | None = None,
        tags: list[str] | None = None,
        category: str | None = None,
        include_archived: bool = False,
        include_deleted: bool = False,
        limit: int = 20,
        offset: int = 0,
        **kwargs: Any,
    ) -> str:
        data = self._service.search(
            query=query,
            tags=tags,
            category=category,
            include_archived=include_archived,
            include_deleted=include_deleted,
            limit=limit,
            offset=offset,
            include_absolute_paths=True,
        )
        return _json({"data": data, "total": len(data), "limit": limit, "offset": offset})


@tool_parameters(
    tool_parameters_schema(
        asset_id=StringSchema("Asset id returned by library_index or library_search"),
        required=["asset_id"],
    )
)
class LibraryAttachTool(_AssetTool):
    """Attach an asset as provider media for the next model turn."""

    def __init__(
        self,
        service: AssetLibraryService | None = None,
        *,
        provider_getter: Callable[[], Any] | None = None,
        supported_media_mimes: tuple[str, ...] | None = None,
        max_media_bytes: int = 20 * 1024 * 1024,
    ) -> None:
        super().__init__(service)
        self._provider_getter = provider_getter
        self._supported_media_mimes = supported_media_mimes
        self._max_media_bytes = max_media_bytes

    @property
    def name(self) -> str:
        return "library_attach"

    @property
    def description(self) -> str:
        return (
            "Attach one library asset as model media. This is strict: if the active provider "
            "does not declare support for the asset MIME, the tool returns an error instead "
            "of falling back to extracted text."
        )

    @property
    def read_only(self) -> bool:
        return True

    async def execute(self, asset_id: str, **kwargs: Any) -> Any:
        try:
            record = self._service.get(asset_id)
        except KeyError:
            return f"Error: Asset not found: {asset_id}"
        if record.status == "deleted":
            return f"Error: Asset is deleted: {asset_id}"
        path = self._service.resolve_library_path(record.path)
        if not path or not path.is_file():
            return f"Error: Asset file not found: {asset_id}"
        if record.size > self._max_media_bytes:
            limit = self._max_media_bytes // (1024 * 1024)
            return f"Error: Asset exceeds media attachment limit ({limit}MB): {asset_id}"

        supported = self._supported_media_mimes
        if supported is None and self._provider_getter is not None:
            supported = provider_supported_media_mimes(self._provider_getter())
        supported = supported or ()
        if not mime_matches(record.mime, supported):
            return (
                "Error: Current provider does not declare media support for "
                f"{record.mime}. Use library_search/content for text, or switch provider."
            )

        raw = Path(path).read_bytes()
        mime = detect_image_mime(raw[:16]) or record.mime
        if mime.startswith("image/"):
            blocks = build_image_content_blocks(
                raw,
                mime,
                str(path),
                f"(Attached library asset: {record.display_name} / {record.asset_id})",
            )
            if blocks and isinstance(blocks[0], dict):
                meta = blocks[0].setdefault("_meta", {})
                if isinstance(meta, dict):
                    meta["strict_media"] = True
                    meta["asset_id"] = record.asset_id
            return blocks
        return (
            "Error: The active provider declares this MIME, but Uniflo has no media adapter "
            f"for {record.mime} yet."
        )
