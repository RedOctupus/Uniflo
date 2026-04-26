import json

import pytest

from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool


@pytest.mark.asyncio
async def test_data_ingest_fetch_provider_mode_compatible(monkeypatch):
    tool = DataIngestFetchTool()

    class _FakeResult:
        def model_dump(self, mode: str = "json"):
            return {
                "platform": "taobao",
                "category": "product",
                "query": "手机",
                "records": [{"id": "r1", "title": "result"}],
                "total": 1,
                "batch_id": "b1",
                "fetched_at": "2026-01-01T00:00:00Z",
                "ttl_seconds": 1800,
                "is_cached": False,
                "errors": [],
            }

    async def _fake_fetch(**kwargs):
        assert kwargs["platform"] == "taobao"
        assert kwargs["category"] == "product"
        assert kwargs["query"] == "手机"
        return _FakeResult()

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.data_ingest_fetch.fetch",
        _fake_fetch,
    )

    result = await tool.execute(platform="taobao", category="product", query="手机")
    payload = json.loads(result.output)

    assert result.success is True
    assert result.metadata["mode"] == "provider"
    assert payload["platform"] == "taobao"
    assert payload["category"] == "product"


@pytest.mark.asyncio
async def test_data_ingest_fetch_provider_mode_merges_constraints_into_adapter_config(monkeypatch):
    tool = DataIngestFetchTool()

    class _FakeResult:
        def model_dump(self, mode: str = "json"):
            return {
                "platform": "weather",
                "category": "forecast",
                "query": "查一下天津明天天气",
                "records": [{"id": "weather_tianjin", "title": "Tianjin weather"}],
                "total": 1,
                "batch_id": "b1",
                "fetched_at": "2026-01-01T00:00:00Z",
                "ttl_seconds": 1800,
                "is_cached": False,
                "errors": [],
            }

    async def _fake_normalize_tool_args_with_policy(**kwargs):
        args = dict(kwargs["args"])
        args["constraints"] = {"location": "Tianjin"}
        return args, {
            "policy_source": "test_fake",
            "normalized_inputs": args,
            "safety_blocks": [],
        }

    async def _fake_fetch(**kwargs):
        assert kwargs["context"]["adapter_config"]["location"] == "Tianjin"
        return _FakeResult()

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.data_ingest_fetch.normalize_tool_args_with_policy",
        _fake_normalize_tool_args_with_policy,
    )
    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.data_ingest_fetch.fetch",
        _fake_fetch,
    )

    result = await tool.execute(
        platform="weather",
        category="forecast",
        query="查一下天津明天天气",
        adapter_name="open_meteo",
    )

    assert result.success is True
    assert result.metadata["mode"] == "provider"
    assert result.metadata["policy_evidence"]["policy_source"] == "test_fake"


@pytest.mark.asyncio
async def test_data_ingest_fetch_provider_empty_real_output_is_failure(monkeypatch):
    tool = DataIngestFetchTool()

    class _FakeResult:
        def model_dump(self, mode: str = "json"):
            return {
                "platform": "weather",
                "category": "forecast",
                "query": "Shanghai weather tomorrow",
                "records": [],
                "total": 0,
                "batch_id": "empty",
                "fetched_at": "2026-01-01T00:00:00Z",
                "ttl_seconds": 1800,
                "is_cached": False,
                "errors": [],
            }

    async def _fake_fetch(**kwargs):
        return _FakeResult()

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.data_ingest_fetch.fetch",
        _fake_fetch,
    )

    result = await tool.execute(
        platform="weather",
        category="forecast",
        query="Shanghai weather tomorrow",
        adapter_name="open_meteo",
    )

    assert result.success is False
    assert result.status == "failed"
    assert result.metadata["policy_evidence"]["safety_blocks"][0]["code"] == "provider_contract_violation"


@pytest.mark.asyncio
async def test_data_ingest_fetch_business_mode_routes_then_fetch(monkeypatch):
    tool = DataIngestFetchTool()

    class _FakeResult:
        def model_dump(self, mode: str = "json"):
            return {
                "platform": "weather",
                "category": "forecast",
                "query": "查上海未来三天天气",
                "records": [{"id": "weather_shanghai", "title": "Shanghai weather"}],
                "total": 1,
                "batch_id": "b2",
                "fetched_at": "2026-01-01T00:00:00Z",
                "ttl_seconds": 1800,
                "is_cached": False,
                "errors": [],
            }

    async def _fake_fetch(**kwargs):
        assert kwargs["platform"] == "weather"
        assert kwargs["category"] == "forecast"
        assert kwargs["context"]["adapter_config"]["city"] == "上海"
        assert kwargs["context"]["adapter_config"]["days"] == 3
        return _FakeResult()

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.data_ingest_fetch.fetch",
        _fake_fetch,
    )

    result = await tool.execute(
        domain="weather",
        resource="forecast",
        query="查上海未来三天天气",
        constraints={"city": "上海", "days": 3},
    )

    assert result.success is True
    assert result.metadata["mode"] == "business"
    assert result.metadata["resolved_platform"] == "weather"
    assert result.metadata["resolved_category"] == "forecast"
    assert "router_reason" in result.metadata


@pytest.mark.asyncio
async def test_data_ingest_fetch_business_mode_routes_travel_to_meituan(monkeypatch):
    tool = DataIngestFetchTool()

    class _FakeResult:
        def model_dump(self, mode: str = "json"):
            return {
                "platform": "meituan",
                "category": "attraction",
                "query": "北京故宫门票",
                "records": [{"id": "ticket_1", "title": "北京故宫门票"}],
                "total": 1,
                "batch_id": "b3",
                "fetched_at": "2026-01-01T00:00:00Z",
                "ttl_seconds": 1800,
                "is_cached": False,
                "errors": [],
            }

    async def _fake_fetch(**kwargs):
        assert kwargs["platform"] == "meituan"
        assert kwargs["category"] == "attraction"
        assert kwargs["context"]["adapter_name"] == "skill"
        assert kwargs["context"]["adapter_config"]["city"] == "北京"
        return _FakeResult()

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.data_ingest_fetch.fetch",
        _fake_fetch,
    )

    result = await tool.execute(
        domain="travel",
        resource="attraction",
        query="北京故宫门票",
        constraints={"city": "北京"},
    )

    assert result.success is True
    assert result.metadata["mode"] == "business"
    assert result.metadata["resolved_platform"] == "meituan"
    assert result.metadata["resolved_category"] == "attraction"
    assert result.metadata["resolved_adapter_name"] == "skill"


@pytest.mark.asyncio
async def test_data_ingest_fetch_business_mode_routes_ticket_alias_to_meituan(
    monkeypatch,
):
    tool = DataIngestFetchTool()

    class _FakeResult:
        def model_dump(self, mode: str = "json"):
            return {
                "platform": "meituan",
                "category": "attraction",
                "query": "北京故宫门票套票",
                "records": [{"id": "ticket_2", "title": "北京故宫门票套票"}],
                "total": 1,
                "batch_id": "b-ticket",
                "fetched_at": "2026-01-01T00:00:00Z",
                "ttl_seconds": 1800,
                "is_cached": False,
                "errors": [],
            }

    async def _fake_fetch(**kwargs):
        assert kwargs["platform"] == "meituan"
        assert kwargs["category"] == "attraction"
        assert kwargs["context"]["adapter_name"] == "skill"
        assert kwargs["context"]["adapter_config"]["city"] == "北京"
        return _FakeResult()

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.data_ingest_fetch.fetch",
        _fake_fetch,
    )

    result = await tool.execute(
        domain="china",
        resource="ticket",
        query="北京故宫门票套票",
        constraints={"city": "北京", "attraction": "故宫"},
    )

    assert result.success is True
    assert result.metadata["mode"] == "business"
    assert result.metadata["resolved_platform"] == "meituan"
    assert result.metadata["resolved_category"] == "attraction"
    assert result.metadata["resolved_adapter_name"] == "skill"


@pytest.mark.asyncio
async def test_data_ingest_fetch_business_mode_routes_local_life_food_to_meituan(
    monkeypatch,
):
    tool = DataIngestFetchTool()

    class _FakeResult:
        def model_dump(self, mode: str = "json"):
            return {
                "platform": "meituan",
                "category": "food",
                "query": "上海适合约会的餐厅团购",
                "records": [{"id": "food_1", "title": "上海餐厅团购"}],
                "total": 1,
                "batch_id": "b4",
                "fetched_at": "2026-01-01T00:00:00Z",
                "ttl_seconds": 1800,
                "is_cached": False,
                "errors": [],
            }

    async def _fake_fetch(**kwargs):
        assert kwargs["platform"] == "meituan"
        assert kwargs["category"] == "food"
        assert kwargs["context"]["adapter_name"] == "skill"
        assert kwargs["context"]["adapter_config"]["city"] == "上海"
        return _FakeResult()

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.data_ingest_fetch.fetch",
        _fake_fetch,
    )

    result = await tool.execute(
        domain="local_life",
        resource="food",
        query="上海适合约会的餐厅团购",
        constraints={"city": "上海"},
    )

    assert result.success is True
    assert result.metadata["resolved_platform"] == "meituan"
    assert result.metadata["resolved_category"] == "food"


@pytest.mark.asyncio
async def test_data_ingest_fetch_blocks_provider_date_coverage_mismatch(monkeypatch):
    tool = DataIngestFetchTool()

    class _FakeResult:
        def model_dump(self, mode: str = "json"):
            return {
                "platform": "weather",
                "category": "forecast",
                "query": "天津天气",
                "records": [
                    {
                        "id": "weather_tianjin_2026_05_01",
                        "title": "天津 2026-05-01",
                        "extra": {"date": "2026-05-01", "provider": "open-meteo"},
                    }
                ],
                "total": 1,
                "batch_id": "b-date",
                "fetched_at": "2026-01-01T00:00:00Z",
                "ttl_seconds": 1800,
                "is_cached": False,
                "errors": [],
            }

    async def _fake_fetch(**kwargs):
        assert kwargs["context"]["adapter_config"]["target_date"] == "2026-05-02"
        return _FakeResult()

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.data_ingest_fetch.fetch",
        _fake_fetch,
    )

    result = await tool.execute(
        platform="weather",
        category="forecast",
        query="天津天气",
        adapter_name="open_meteo",
        adapter_config={"location": "天津", "target_date": "2026-05-02"},
        provider_config_schema={
            "output_verification": {
                "coverage": [
                    {
                        "input": {"path": "adapter_config.target_date"},
                        "record": {"paths": ["extra.date", "date"]},
                    }
                ]
            }
        },
    )

    assert result.success is False
    assert result.status == "failed"
    assert "coverage mismatch" in result.error


@pytest.mark.asyncio
async def test_data_ingest_fetch_uses_contract_declared_output_range_verification(monkeypatch):
    tool = DataIngestFetchTool()

    class _FakeResult:
        def model_dump(self, mode: str = "json"):
            return {
                "platform": "weather",
                "category": "forecast",
                "query": "天津天气",
                "records": [
                    {"id": "r1", "title": "天津 2026-05-02", "extra": {"date": "2026-05-02"}}
                ],
                "total": 1,
                "batch_id": "b-range",
                "fetched_at": "2026-01-01T00:00:00Z",
                "ttl_seconds": 1800,
                "is_cached": False,
                "errors": [],
            }

    async def _fake_fetch(**kwargs):
        assert kwargs["context"]["adapter_config"]["start_date"] == "2026-05-02"
        assert kwargs["context"]["adapter_config"]["end_date"] == "2026-05-03"
        return _FakeResult()

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.data_ingest_fetch.fetch",
        _fake_fetch,
    )

    result = await tool.execute(
        platform="weather",
        category="forecast",
        query="天津天气",
        adapter_name="open_meteo",
        adapter_config={
            "location": "天津",
            "date_range": {"start": "2026-05-02", "end": "2026-05-03"},
            "start_date": "2026-05-02",
            "end_date": "2026-05-03",
        },
        provider_config_schema={
            "output_verification": {
                "coverage": [
                    {
                        "input": {
                            "range": {
                                "start_path": "adapter_config.start_date",
                                "end_path": "adapter_config.end_date",
                                "expand": "date",
                            }
                        },
                        "record": {"paths": ["extra.date"]},
                    }
                ]
            }
        },
    )

    assert result.success is False
    assert result.status == "failed"
    assert "2026-05-03" in result.error
