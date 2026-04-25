import asyncio
import json

from modules.data_ingest.core import data_ingest_service
from modules.data_ingest.core.models import FetchContext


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


async def _run_meituan_fetch_uses_skill(monkeypatch):
    async def fake_run_meituan_skill(
        query,
        *,
        city="北京",
        timeout=120.0,
        env=None,
    ):
        assert query == "北京故宫门票"
        assert city == "北京"
        return {
            "success": True,
            "output": "小团查到「故宫博物院」门票需要提前预约。",
            "error": None,
            "exit_code": 0,
            "command": ["mttravel", city, query],
            "city": city,
            "skill_id": "meituan-travel",
            "skill_md_path": "/repo/skills/default/meituan-travel/SKILL.md",
        }

    monkeypatch.setattr(
        "modules.data_ingest.adapters.meituan_travel.run_meituan_skill",
        fake_run_meituan_skill,
    )

    result = await data_ingest_service.fetch(
        "meituan",
        "attraction",
        "北京故宫门票",
        context=FetchContext(
            ttl_seconds=0,
            force_refresh=True,
            adapter_name="skill",
            adapter_config={"city": "北京"},
        ),
    )

    assert result.platform.value == "meituan"
    assert result.category.value == "attraction"
    assert result.total == 1
    assert result.records[0].id.startswith("meituan_attraction_")
    assert result.records[0].extra["skill_id"] == "meituan-travel"
    assert "故宫博物院" in result.records[0].extra["cli_output"]


def test_meituan_fetch_uses_skill(monkeypatch):
    asyncio.run(_run_meituan_fetch_uses_skill(monkeypatch))


async def _run_meituan_fetch_prefers_query_city_over_weak_default(monkeypatch):
    seen = {}

    async def fake_run_meituan_skill(
        query,
        *,
        city="北京",
        timeout=120.0,
        env=None,
    ):
        seen["query"] = query
        seen["city"] = city
        return {
            "success": True,
            "output": "小团查到上海外滩附近酒店和餐饮推荐。",
            "error": None,
            "exit_code": 0,
            "command": ["mttravel", city, query],
            "city": city,
            "skill_id": "meituan-travel",
            "skill_md_path": "/repo/skills/default/meituan-travel/SKILL.md",
        }

    monkeypatch.setattr(
        "modules.data_ingest.adapters.meituan_travel.run_meituan_skill",
        fake_run_meituan_skill,
    )

    result = await data_ingest_service.fetch(
        "meituan",
        "attraction",
        "上海两天旅行，找住得方便的酒店、吃饭和景点门票",
        context=FetchContext(
            ttl_seconds=0,
            force_refresh=True,
            adapter_name="skill",
            adapter_config={"city": "北京"},
        ),
    )

    assert seen["city"] == "上海"
    assert result.records[0].location == "上海"
    assert result.records[0].extra["command"][1] == "上海"


def test_meituan_fetch_prefers_query_city_over_weak_default(monkeypatch):
    asyncio.run(_run_meituan_fetch_prefers_query_city_over_weak_default(monkeypatch))
