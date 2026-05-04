"""Asset discovery tool."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from uniflo.agent.tools.base import Tool, tool_parameters
from uniflo.agent.tools.schema import IntegerSchema, ObjectSchema, StringSchema
from uniflo.assets.service import AssetService
from uniflo.assets.store import AssetStore


@tool_parameters(
    ObjectSchema(
        {
            "action": StringSchema(
                "Asset action to run",
                enum=["search", "get", "list"],
            ),
            "query": StringSchema("Short keyword query for action='search'"),
            "type": StringSchema("Optional asset type filter, e.g. application"),
            "limit": IntegerSchema(
                5,
                description="Maximum number of records to return",
                minimum=1,
                maximum=50,
            ),
            "asset_id": StringSchema("Asset id for action='get'"),
        },
        required=["action"],
    ).to_json_schema()
)
class AssetsTool(Tool):
    """Read-only search and lookup for workspace assets."""

    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace
        self.service = AssetService(AssetStore(workspace / "assets" / "assets.json"))

    @property
    def name(self) -> str:
        return "assets"

    @property
    def description(self) -> str:
        return (
            "Read-only workspace asset lookup. Use action='search' to find reusable "
            "Application assets by short keyword query, then call read_file on the "
            "returned SKILL.md path before reuse. This tool returns asset records only; "
            "it never returns full asset contents, writes files, executes Applications, "
            "or creates Runs. For a complex request that may need multiple capabilities, "
            "the first asset search should be called alone; wait for its result before "
            "reading individual skills or calling external tools."
        )

    @property
    def read_only(self) -> bool:
        return True

    async def execute(
        self,
        action: str,
        query: str | None = None,
        type: str | None = None,
        limit: int | None = None,
        asset_id: str | None = None,
        **kwargs: Any,
    ) -> str:
        try:
            if action == "search":
                data = self.service.search(
                    query=query or "",
                    type=self._clean_optional(type),
                    limit=limit or 5,
                )
                return self._ok(data)

            if action == "get":
                clean_id = (asset_id or "").strip()
                if not clean_id:
                    return self._error("asset_id is required")
                return self._ok(self.service.get(clean_id))

            if action == "list":
                data = self.service.list(
                    type=self._clean_optional(type),
                    limit=limit or 10,
                )
                return self._ok(data)

            return self._error(f"unknown action: {action}")
        except Exception as exc:
            return self._error(str(exc))

    @staticmethod
    def _clean_optional(value: str | None) -> str | None:
        text = (value or "").strip()
        return text or None

    @staticmethod
    def _ok(data: Any) -> str:
        return json.dumps({"ok": True, "data": data, "errors": []}, ensure_ascii=False)

    @staticmethod
    def _error(error: str) -> str:
        return json.dumps({"ok": False, "data": None, "errors": [error]}, ensure_ascii=False)
