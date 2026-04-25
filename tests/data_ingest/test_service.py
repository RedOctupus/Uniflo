import asyncio
import json
from types import SimpleNamespace

from modules.data_ingest.core import data_ingest_service
from modules.data_ingest.core.connectors import (
    _extract_weather_location,
    _select_open_meteo_location,
)
from modules.data_ingest.core.models import FetchContext
from modules.orchestration.skill_runtime.input_normalization import (
    normalize_tool_args_with_llm,
)
from shared.config.backend_config import config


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


async def _run_weather_location_extracts_tianjin_from_complex_query():
    result = await data_ingest_service.fetch(
        "weather",
        "forecast",
        "我下周末想去天津玩两天，带一个孩子，帮我安排天气注意事项",
        context=FetchContext(
            ttl_seconds=0,
            force_refresh=True,
            adapter_name="mock",
        ),
    )

    assert result.records
    assert result.records[0].location == "天津"
    assert "我下" not in result.records[0].location


def test_weather_location_extracts_tianjin_from_complex_query():
    asyncio.run(_run_weather_location_extracts_tianjin_from_complex_query())


async def _run_skill_input_normalizer_uses_llm_for_tool_args(monkeypatch):
    class FakeLLM:
        async def ask(self, *args, **kwargs):
            return json.dumps(
                {
                    "args": {
                        "platform": "weather",
                        "category": "forecast",
                        "query": "查一下泸州明天天气",
                        "adapter_name": "open_meteo",
                        "adapter_config": {"location": "Luzhou"},
                    },
                    "confidence": 0.91,
                    "changed_fields": ["adapter_config.location"],
                    "reason": "normalized from the Chinese place name using tool schema",
                }
            )

    fake_config = SimpleNamespace(
        model="fake-model",
        base_url="http://127.0.0.1:9999/v1",
        api_key="",
        api_type="openai",
    )
    monkeypatch.setitem(config.llm, "default", fake_config)
    monkeypatch.setattr("modules.orchestration.runtime.llm_impl.LLM", lambda: FakeLLM())

    normalized = await normalize_tool_args_with_llm(
        tool_name="data_ingest_fetch",
        args={
            "platform": "weather",
            "category": "forecast",
            "query": "查一下泸州明天天气",
            "adapter_name": "open_meteo",
            "adapter_config": {},
        },
        user_inputs={"query": "查一下泸州明天天气"},
    )

    assert normalized["adapter_config"]["location"] == "Luzhou"
    assert normalized["query"] == "查一下泸州明天天气"


def test_skill_input_normalizer_uses_llm_for_tool_args(monkeypatch):
    asyncio.run(_run_skill_input_normalizer_uses_llm_for_tool_args(monkeypatch))


async def _run_skill_input_normalizer_merges_constraints_into_provider_config(monkeypatch):
    class FakeLLM:
        async def ask(self, *args, **kwargs):
            return json.dumps(
                {
                    "args": {
                        "platform": "weather",
                        "category": "forecast",
                        "query": "查一下天津明天天气",
                        "adapter_name": "open_meteo",
                        "constraints": {"location": "Tianjin", "date_range": "明天"},
                    },
                    "confidence": 0.92,
                    "changed_fields": ["constraints.location"],
                    "reason": "normalized location into provider-consumable constraints",
                }
            )

    fake_config = SimpleNamespace(
        model="fake-model",
        base_url="http://127.0.0.1:9999/v1",
        api_key="",
        api_type="openai",
    )
    monkeypatch.setitem(config.llm, "default", fake_config)
    monkeypatch.setattr("modules.orchestration.runtime.llm_impl.LLM", lambda: FakeLLM())

    normalized = await normalize_tool_args_with_llm(
        tool_name="data_ingest_fetch",
        args={
            "platform": "weather",
            "category": "forecast",
            "query": "查一下天津明天天气",
            "adapter_name": "open_meteo",
            "adapter_config": {},
        },
        user_inputs={"query": "查一下天津明天天气"},
    )

    assert normalized["adapter_config"]["location"] == "Tianjin"
    assert normalized["adapter_config"]["date_range"] == "明天"
    assert normalized["constraints"]["location"] == "Tianjin"


def test_skill_input_normalizer_merges_constraints_into_provider_config(monkeypatch):
    asyncio.run(_run_skill_input_normalizer_merges_constraints_into_provider_config(monkeypatch))


def test_weather_location_extraction_is_not_tianjin_hardcoded():
    assert _extract_weather_location("查一下泸州明天天气") == "泸州"
    assert _extract_weather_location("帮我看看大理周末天气") == "大理"
    assert _extract_weather_location("帮我查一下 San Diego 明天天气") == "San Diego"
    assert _extract_weather_location("weather forecast for San Diego tomorrow") == "San Diego"


def test_open_meteo_location_selector_rejects_low_confidence_wrong_place():
    assert (
        _select_open_meteo_location(
            "杭州",
            [
                {
                    "name": "杭州",
                    "latitude": 30.06517,
                    "longitude": 102.19527,
                    "feature_code": "PPL",
                    "country": "中国",
                    "admin1": "四川",
                }
            ],
        )
        is None
    )


def test_open_meteo_location_selector_prefers_populated_admin_result():
    selected = _select_open_meteo_location(
        "上海",
        [
            {
                "name": "上海",
                "latitude": 29.32955,
                "longitude": 121.05804,
                "feature_code": "PPL",
                "admin1": "浙江",
            },
            {
                "name": "上海",
                "latitude": 31.22222,
                "longitude": 121.45806,
                "feature_code": "PPLA",
                "population": 24874500,
                "admin1": "上海市",
            },
        ],
    )

    assert selected is not None
    assert selected["admin1"] == "上海市"


def test_open_meteo_location_selector_keeps_localized_high_population_match():
    selected = _select_open_meteo_location(
        "San Diego",
        [
            {
                "name": "聖地牙哥",
                "latitude": 32.71571,
                "longitude": -117.16472,
                "feature_code": "PPLA2",
                "country_code": "US",
                "country": "美国",
                "admin1": "加州",
                "population": 1394928,
            },
            {
                "name": "San Diego",
                "latitude": 10.33623,
                "longitude": -73.18203,
                "feature_code": "PPLA2",
                "country_code": "CO",
                "country": "哥伦比亚",
                "population": 18531,
            },
        ],
    )

    assert selected is not None
    assert selected["country_code"] == "US"
