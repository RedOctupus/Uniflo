from __future__ import annotations

from typing import Any, List

from modules.business_logic import normalize
from modules.orchestration.runtime.tools.base import BaseTool, ToolResult


class DataNormalizeTool(BaseTool):
    name: str = "data_ingest_normalize"
    description: str = (
        "Normalize and aggregate one or more DataResult objects into workflow-friendly grouped output."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "data_results": {
                "type": "array",
                "description": "Array of DataResult objects or JSON strings.",
                "items": {"type": "object"},
            }
        },
        "required": ["data_results"],
    }

    async def execute(self, data_results: List[Any], **kwargs: Any) -> ToolResult:
        normalized_result = normalize(data_results)
        return self.success_response(normalized_result.model_dump(mode="json"))
