"""Unified catalog item model for apps, skills, MCP servers, and indexed assets.

``AppItem`` is the stable contract for management UI and lightweight "market" views.
Source-specific fields live under ``provenance``; see ``docs/CATALOG_APP_ITEM.md``.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

AppItemKind = Literal[
    "asset_application",
    "asset_file",
    "skill",
    "workflow_app",
    "second_level_run_skill",
    "mcp_server",
]


@dataclass(slots=True)
class AppItem:
    """Single row in the unified catalog (application management / store views)."""

    id: str
    kind: AppItemKind
    title: str
    subtitle: str | None = None
    description: str | None = None
    path: str | None = None
    source: str | None = None
    api_detail: str | None = None
    provenance: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
