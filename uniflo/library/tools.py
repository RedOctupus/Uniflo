"""Agent tools for the user-level library."""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from uniflo.agent.access_policy import ToolAccessPolicy
from uniflo.agent.tool_access import AccessRequestInterrupt, grant_allows
from uniflo.agent.tools.base import Tool, tool_parameters
from uniflo.agent.tools.schema import (
    ArraySchema,
    BooleanSchema,
    IntegerSchema,
    StringSchema,
    tool_parameters_schema,
)
from uniflo.library.media import mime_matches, provider_supported_media_mimes
from uniflo.library.service import LibraryService
from uniflo.utils.helpers import build_image_content_blocks, detect_image_mime


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


class _LibraryTool(Tool):
    def __init__(self, service: LibraryService | None = None) -> None:
        self._service = service or LibraryService()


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
class LibraryIndexTool(_LibraryTool):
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
            self._service.get_payload(record.file_id, include_absolute_paths=True)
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
class LibrarySearchTool(_LibraryTool):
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
        file_id=StringSchema("File id returned by library_index or library_search"),
        required=["file_id"],
    )
)
class LibraryAttachTool(_LibraryTool):
    """Attach a library file as provider media for the next model turn."""

    def __init__(
        self,
        service: LibraryService | None = None,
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
            "Attach one library file as model media. This is strict: if the active provider "
            "does not declare support for the file MIME, the tool returns an error instead "
            "of falling back to extracted text."
        )

    @property
    def read_only(self) -> bool:
        return True

    async def execute(self, file_id: str, **kwargs: Any) -> Any:
        try:
            record = self._service.get(file_id)
        except KeyError:
            return f"Error: Library file not found: {file_id}"
        if record.status == "deleted":
            return f"Error: Library file is deleted: {file_id}"
        path = self._service.resolve_library_path(record.path)
        if not path or not path.is_file():
            return f"Error: Library file not found: {file_id}"
        if record.size > self._max_media_bytes:
            limit = self._max_media_bytes // (1024 * 1024)
            return f"Error: Library file exceeds media attachment limit ({limit}MB): {file_id}"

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
                f"(Attached library file: {record.display_name} / {record.file_id})",
            )
            if blocks and isinstance(blocks[0], dict):
                meta = blocks[0].setdefault("_meta", {})
                if isinstance(meta, dict):
                    meta["strict_media"] = True
                    meta["file_id"] = record.file_id
            return blocks
        return (
            "Error: The active provider declares this MIME, but Uniflo has no media adapter "
            f"for {record.mime} yet."
        )


@tool_parameters(
    tool_parameters_schema(
        path=StringSchema("Source file path to import into the Library"),
        display_name=StringSchema("Optional display name", nullable=True),
        tags=ArraySchema(StringSchema("Tag"), description="Optional library tags"),
        category=StringSchema("Optional category", nullable=True),
        notes=StringSchema("Optional notes", nullable=True),
        required=["path"],
    )
)
class LibraryImportTool(_LibraryTool):
    """Import a workspace or authorized local file into the user Library."""

    def __init__(
        self,
        service: LibraryService | None = None,
        *,
        workspace: Path | None = None,
        access_policy: ToolAccessPolicy | None = None,
        tool_access_service: Any = None,
    ) -> None:
        super().__init__(service)
        self._workspace = workspace
        self._access_policy = access_policy
        self._tool_access_service = tool_access_service

    @property
    def name(self) -> str:
        return "library_import"

    @property
    def description(self) -> str:
        return (
            "Import a file into the user's shared long-term Library. Workspace files can be imported directly; "
            "local files outside the workspace require explicit user authorization."
        )

    @property
    def exclusive(self) -> bool:
        return True

    async def execute(
        self,
        path: str,
        display_name: str | None = None,
        tags: list[str] | None = None,
        category: str | None = None,
        notes: str | None = None,
        **kwargs: Any,
    ) -> str:
        if not path or not str(path).strip():
            return "Error: path is required"
        src = Path(path).expanduser()
        if not src.is_absolute() and self._workspace is not None:
            src = self._workspace / src
        src = src.resolve(strict=False)
        grant = kwargs.get("_access_grant")
        if self._access_policy is not None:
            decision = self._access_policy.check_path("library_import", src)
            if not decision.allowed:
                if not grant_allows(grant, tool_name=self.name, operation="library_import", path=src):
                    if decision.requestable and self._tool_access_service is not None:
                        request = self._tool_access_service.make_request(
                            session_key=kwargs.get("_runtime_session_key"),
                            tool_name=self.name,
                            operation="library_import",
                            paths=[src],
                            reason=decision.reason,
                            matched_rule=decision.matched_rule,
                            context={
                                "source_path": str(src),
                                "operations": [{"action": "library_import", "source": str(src)}],
                            },
                        )
                        raise AccessRequestInterrupt(request)
                    return f"Error: {decision.error_message()}"
        if not src.is_file():
            return f"Error: Source is not a file: {src}"
        try:
            record = self._service.ingest_bytes(
                filename=src.name,
                data=src.read_bytes(),
                tags=tags or [],
                category=category,
                source=str(src),
                notes=notes,
                display_name=display_name,
            )
        except Exception as exc:
            return f"Error: Library import failed: {exc}"
        return _json({"ok": True, "file": self._service.get_payload(record.file_id, include_absolute_paths=True)})
