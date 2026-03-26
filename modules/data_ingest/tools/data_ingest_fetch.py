from __future__ import annotations

from typing import Any, Dict, Optional

from modules.orchestration.runtime.tools.base import BaseTool, ToolResult

from modules.data_ingest.core import FetchContext, data_ingest_service


class DataIngestFetchTool(BaseTool):
    name: str = "data_ingest_fetch"
    description: str = (
        "Fetch public platform data through the unified data-ingest layer and return a DataResult JSON object."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "platform": {"type": "string"},
            "category": {"type": "string"},
            "query": {"type": "string"},
            "ttl_seconds": {"type": "integer", "default": 1800},
            "force_refresh": {"type": "boolean", "default": False},
            "max_retries": {"type": "integer", "default": 2},
            "min_interval_seconds": {"type": "number", "default": 0},
            "adapter_name": {"type": "string", "default": "mock"},
            "adapter_config": {"type": "object"},
        },
        "required": ["platform", "category", "query"],
    }

    async def execute(
        self,
        platform: str,
        category: str,
        query: str,
        ttl_seconds: int = 1800,
        force_refresh: bool = False,
        max_retries: int = 2,
        min_interval_seconds: float = 0.0,
        adapter_name: str = "mock",
        adapter_config: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> ToolResult:
        result = await data_ingest_service.fetch(
            platform=platform,
            category=category,
            query=query,
            context=FetchContext(
                ttl_seconds=ttl_seconds,
                force_refresh=force_refresh,
                max_retries=max_retries,
                min_interval_seconds=min_interval_seconds,
                adapter_name=adapter_name,
                adapter_config=adapter_config or {},
            ),
        )
        return self.success_response(result.model_dump(mode="json"))
