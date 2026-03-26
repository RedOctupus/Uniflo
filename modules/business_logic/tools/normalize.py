from __future__ import annotations

import json
from collections import defaultdict
from typing import Any, Dict, List

from modules.orchestration.runtime.tools.base import BaseTool, ToolResult

from modules.data_ingest.core.models import DataResult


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
        parsed: List[DataResult] = []
        for item in data_results:
            if isinstance(item, str):
                item = json.loads(item)
            parsed.append(DataResult(**item))

        grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for result in parsed:
            key = f"{result.platform.value}:{result.category.value}"
            grouped[key].extend([record.model_dump(mode="json") for record in result.records])

        payload = {
            "sources": [
                {
                    "platform": result.platform.value,
                    "category": result.category.value,
                    "batch_id": result.batch_id,
                    "total": result.total,
                }
                for result in parsed
            ],
            "grouped_records": grouped,
            "total_records": sum(result.total for result in parsed),
        }
        return self.success_response(payload)
