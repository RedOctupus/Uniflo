import asyncio
import json

from modules.data_ingest.core import data_ingest_service


async def _run_data_ingest_fetch_and_cache():
    first = await data_ingest_service.fetch("taobao", "product", "iphone")
    second = await data_ingest_service.fetch("taobao", "product", "iphone")

    assert first.platform.value == "taobao"
    assert first.category.value == "product"
    assert first.total >= 1
    assert first.records[0].id.startswith("taobao_product_")
    assert second.is_cached is True
    json.loads(first.model_dump_json())


def test_data_ingest_fetch_and_cache_sync():
    asyncio.run(_run_data_ingest_fetch_and_cache())


async def _run_data_ingest_no_fallback_to_unrelated_mock_data():
    result = await data_ingest_service.fetch("ctrip", "hotel", "帮我找杭州出差酒店")

    assert result.platform.value == "ctrip"
    assert result.category.value == "hotel"
    assert result.total == 0
    assert result.records == []
    assert any("no mock records matched query" in error for error in result.errors)


def test_data_ingest_no_fallback_to_unrelated_mock_data():
    asyncio.run(_run_data_ingest_no_fallback_to_unrelated_mock_data())
