import asyncio
import json

import pytest

from modules.business_logic.tools.normalize import DataNormalizeTool


def test_data_normalize_tool():
    tool = DataNormalizeTool()

    dr_dict = {
        "query": "test query",
        "fetched_at": "2023-01-01T00:00:00Z",
        "ttl_seconds": 3600,
        "is_cached": False,
        "platform": "taobao",
        "category": "product",
        "total": 2,
        "records": [
            {"id": "1", "title": "prod1", "source_url": "url1"},
            {"id": "2", "title": "prod2", "source_url": "url2"},
        ],
        "batch_id": "batch1",
    }

    result = asyncio.run(tool.execute([dr_dict]))

    output = json.loads(result.output)
    assert output["total_records"] == 2
    assert len(output["sources"]) == 1
    assert "taobao:product" in output["grouped_records"]
    assert len(output["grouped_records"]["taobao:product"]) == 2
