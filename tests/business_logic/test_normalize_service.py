import json

import pytest

from modules.business_logic.services.normalize import NormalizeService
from modules.data_ingest.core.models import DataResult
from shared.schemas.final_result import FinalResult
from shared.schemas.normalized_result import NormalizedResult


def test_normalize_data():
    # Setup
    dr1 = DataResult(
        query="test query",
        fetched_at="2023-01-01T00:00:00Z",
        ttl_seconds=3600,
        is_cached=False,
        platform="taobao",
        category="product",
        total=2,
        records=[
            {"id": "1", "title": "prod1", "source_url": "url1"},
            {"id": "2", "title": "prod2", "source_url": "url2"},
        ],
        batch_id="batch1",
    )
    dr2_json = json.dumps(
        {
            "query": "test query",
            "fetched_at": "2023-01-01T00:00:00Z",
            "ttl_seconds": 3600,
            "is_cached": False,
            "platform": "xiaohongshu",
            "category": "content",
            "total": 1,
            "records": [{"id": "3", "title": "note1", "source_url": "url3"}],
            "batch_id": "batch2",
        }
    )
    dr3_dict = {
        "query": "test query",
        "fetched_at": "2023-01-01T00:00:00Z",
        "ttl_seconds": 3600,
        "is_cached": False,
        "platform": "taobao",
        "category": "product",
        "total": 1,
        "records": [{"id": "4", "title": "prod3", "source_url": "url4"}],
        "batch_id": "batch3",
    }

    # Execute
    result = NormalizeService.normalize_data([dr1, dr2_json, dr3_dict])

    # Assert
    assert isinstance(result, NormalizedResult)
    assert result.total_records == 4
    assert len(result.sources) == 3
    assert result.sources[0]["platform"] == "taobao"
    assert result.sources[0]["total"] == 2

    assert "taobao:product" in result.grouped_records
    assert "xiaohongshu:content" in result.grouped_records
    assert len(result.grouped_records["taobao:product"]) == 3
    assert len(result.grouped_records["xiaohongshu:content"]) == 1


def test_build_final_result():
    # Setup
    request = "find some products"
    dr1 = DataResult(
        query="test query",
        fetched_at="2023-01-01T00:00:00Z",
        ttl_seconds=3600,
        is_cached=False,
        platform="taobao",
        category="product",
        total=2,
        records=[
            {"id": "1", "title": "prod1", "source_url": "url1"},
            {"id": "2", "title": "prod2", "source_url": "url2"},
        ],
        batch_id="batch1",
    )
    normalized = NormalizeService.normalize_data([dr1])

    # Execute
    final_result = NormalizeService.build_final_result(request, [dr1], normalized)

    # Assert
    assert isinstance(final_result, FinalResult)
    assert final_result.request == request
    assert final_result.total_records == 2
    assert len(final_result.sources) == 1
    assert "taobao:product" in final_result.grouped_records
    assert final_result.summary == "Collected 1 batches and normalized 2 records."
