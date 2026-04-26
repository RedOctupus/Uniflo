from __future__ import annotations

import asyncio
import hashlib
import json
import re
import time
from abc import ABC, abstractmethod
from copy import deepcopy
from typing import Any, Dict, Iterable, List, Tuple

import httpx

from modules.data_ingest.core.models import (
    Category,
    DataResult,
    FetchContext,
    Platform,
    Record,
    utc_now_iso,
)


def _make_batch_id(platform: Platform, category: Category, query: str) -> str:
    digest = hashlib.sha1(f"{platform}:{category}:{query}:{time.time()}".encode()).hexdigest()[:6]
    date = time.strftime("%Y%m%d", time.gmtime())
    return f"b-{date}-{digest}"


def _cache_key(platform: Platform, category: Category, query: str, adapter: str) -> str:
    return f"{platform.value}:{category.value}:{adapter}:{query.strip().lower()}"


_TEMPLATE_PATTERN = re.compile(r"\{\{\s*([^}]+?)\s*\}\}")


def _render_contract_object(spec: Any, context: Dict[str, Any]) -> Any:
    if isinstance(spec, dict):
        rendered: Dict[str, Any] = {}
        for key, value in spec.items():
            item = _render_contract_object(value, context)
            if item not in (None, ""):
                rendered[key] = item
        return rendered
    if isinstance(spec, list):
        return [_render_contract_object(item, context) for item in spec]
    return _render_contract_value(spec, context)


def _render_contract_value(spec: Any, context: Dict[str, Any], *, item: Any = None, index: int | None = None) -> Any:
    if isinstance(spec, dict):
        path = spec.get("path")
        if path:
            return _contract_path(context=context, path=str(path), item=item, index=index)
        template = spec.get("template")
        if template is not None:
            return _render_contract_value(template, context, item=item, index=index)
        return _render_contract_object(spec, context)
    if not isinstance(spec, str):
        return spec
    matches = list(_TEMPLATE_PATTERN.finditer(spec))
    if not matches:
        return spec
    if len(matches) == 1 and matches[0].span() == (0, len(spec)):
        return _contract_path(context=context, path=matches[0].group(1), item=item, index=index)
    rendered = spec
    for match in matches:
        value = _contract_path(context=context, path=match.group(1), item=item, index=index)
        rendered = rendered.replace(match.group(0), "" if value is None else str(value))
    return rendered


def _contract_path(
    *,
    context: Dict[str, Any],
    path: str,
    item: Any = None,
    index: int | None = None,
) -> Any:
    if path == "item":
        return item
    if path.startswith("item."):
        return _path_get(item, path[len("item.") :])
    if path.endswith("[]"):
        value = _path_get(context, path[:-2])
        if isinstance(value, list) and index is not None and index < len(value):
            return value[index]
        return None
    return _path_get(context, path)


def _path_get(container: Any, path: str) -> Any:
    current = container
    for part in str(path or "").split("."):
        if part == "":
            continue
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                return None
        else:
            return None
    return current


def _records_from_contract(
    *,
    payload: Dict[str, Any],
    adapter_config: Dict[str, Any],
    query: str,
    records_contract: Dict[str, Any],
) -> List[Dict[str, Any]]:
    array = _path_get(payload, str(records_contract.get("array_path") or ""))
    if not isinstance(array, list):
        return []
    fields = records_contract.get("fields")
    if not isinstance(fields, dict):
        return []
    records: List[Dict[str, Any]] = []
    context = {"payload": payload, "adapter_config": adapter_config, "query": query}
    for index, item in enumerate(array):
        raw_record = _render_record_fields(
            fields,
            context=context,
            item=item,
            index=index,
        )
        if isinstance(raw_record, dict):
            records.append(raw_record)
    return records


def _render_record_fields(
    fields: Dict[str, Any],
    *,
    context: Dict[str, Any],
    item: Any,
    index: int,
) -> Dict[str, Any]:
    rendered: Dict[str, Any] = {}
    for key, spec in fields.items():
        if isinstance(spec, dict) and "path" not in spec and "template" not in spec:
            value = _render_record_fields(spec, context=context, item=item, index=index)
        elif isinstance(spec, list):
            value = [
                _render_contract_value(entry, context, item=item, index=index)
                for entry in spec
            ]
        else:
            value = _render_contract_value(spec, context, item=item, index=index)
        if value not in (None, ""):
            rendered[key] = value
    return rendered


class BaseConnector(ABC):
    platform: Platform
    category: Category

    def __init__(self) -> None:
        self._cache: Dict[str, Tuple[float, DataResult]] = {}
        self._last_fetch_at: float = 0.0

    async def fetch(self, query: str, context: FetchContext) -> DataResult:
        key = _cache_key(self.platform, self.category, query, context.adapter_name)
        if not context.force_refresh and context.ttl_seconds > 0 and key in self._cache:
            expires_at, cached = self._cache[key]
            if time.time() < expires_at:
                copied = cached.model_copy(deep=True)
                copied.is_cached = True
                copied.fetched_at = utc_now_iso()
                return copied

        if context.min_interval_seconds > 0:
            delay = context.min_interval_seconds - (time.time() - self._last_fetch_at)
            if delay > 0:
                await asyncio.sleep(delay)

        errors: List[str] = []
        records: List[Record] = []
        for attempt in range(context.max_retries + 1):
            try:
                execution_contract = (
                    context.adapter_config.get("_provider_execution_contract")
                    if isinstance(context.adapter_config, dict)
                    else None
                )
                if isinstance(execution_contract, dict):
                    raw_records, errors = await self._fetch_contract_adapter(
                        query=query,
                        adapter_config=context.adapter_config,
                        execution_contract=execution_contract,
                    )
                else:
                    raw_records, errors = await self._fetch_adapter(
                        query=query,
                        adapter_name=context.adapter_name,
                        adapter_config=context.adapter_config,
                    )
                records = [self._coerce_record(item) for item in raw_records]
                break
            except Exception as exc:  # pragma: no cover - defensive
                errors.append(f"attempt {attempt + 1} failed: {exc}")
                if attempt >= context.max_retries:
                    records = []
                    break

        self._last_fetch_at = time.time()
        result = DataResult(
            batch_id=_make_batch_id(self.platform, self.category, query),
            query=query,
            platform=self.platform,
            category=self.category,
            fetched_at=utc_now_iso(),
            ttl_seconds=context.ttl_seconds,
            is_cached=False,
            total=len(records),
            records=records,
            errors=errors,
        )
        if context.ttl_seconds > 0:
            self._cache[key] = (time.time() + context.ttl_seconds, result.model_copy(deep=True))
        return result

    def _coerce_record(self, raw: Dict[str, Any]) -> Record:
        payload = dict(raw)
        payload.setdefault("currency", "CNY")
        payload.setdefault("tags", [])
        payload.setdefault("extra", {})
        return Record(**payload)

    @abstractmethod
    async def _fetch_adapter(
        self,
        query: str,
        adapter_name: str,
        adapter_config: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        raise NotImplementedError

    async def _fetch_contract_adapter(
        self,
        *,
        query: str,
        adapter_config: Dict[str, Any],
        execution_contract: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        if str(execution_contract.get("type") or "").lower() != "http":
            return [], ["provider execution contract type is unsupported"]
        timeout = _float_or_none(adapter_config.get("timeout"))
        if timeout is None:
            timeout = _float_or_none(execution_contract.get("timeout_seconds")) or 20.0
        context = {
            "query": query,
            "adapter_config": adapter_config,
        }
        method = str(execution_contract.get("method") or "GET").upper()
        url = _render_contract_value(execution_contract.get("url"), context)
        if not url:
            return [], ["provider execution contract missing url"]
        params = _render_contract_object(execution_contract.get("params") or {}, context)
        headers = _render_contract_object(execution_contract.get("headers") or {}, context)
        body = _render_contract_object(execution_contract.get("body") or {}, context)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.request(
                method,
                url,
                params=params or None,
                headers=headers or None,
                json=body or None,
            )
            response.raise_for_status()
            payload = response.json()
        records_contract = execution_contract.get("records")
        if not isinstance(records_contract, dict):
            return [], ["provider execution contract missing records mapping"]
        return _records_from_contract(
            payload=payload,
            adapter_config=adapter_config,
            query=query,
            records_contract=records_contract,
        ), []


def _filter_records(records: Iterable[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
    items = list(records)
    q = query.strip().lower()
    if not q:
        return [deepcopy(item) for item in items]

    stop_terms = {
        "帮我",
        "我想",
        "一个",
        "一下",
        "整理",
        "推荐",
        "查询",
        "查找",
        "看看",
        "出差",
        "旅行",
        "攻略",
        "内容",
        "笔记",
        "酒店",
        "住宿",
        "商品",
        "购买",
        "比价",
    }
    terms = {q}
    for chunk in re.findall(r"[\u4e00-\u9fff]{2,}|[a-z0-9]{2,}", q):
        terms.add(chunk)
        if re.fullmatch(r"[\u4e00-\u9fff]{3,}", chunk):
            max_width = min(4, len(chunk))
            for width in range(2, max_width + 1):
                for idx in range(0, len(chunk) - width + 1):
                    terms.add(chunk[idx : idx + width])
    significant_terms = {term for term in terms if term not in stop_terms}
    match_terms = significant_terms or terms

    out = []
    for record in items:
        blob = json.dumps(record, ensure_ascii=False).lower()
        if any(term in blob for term in match_terms):
            out.append(deepcopy(record))
    return out


MOCK_DATA: Dict[Tuple[str, str], List[Dict[str, Any]]] = {
    ("taobao", "product"): [
        {
            "id": "taobao_product_7823910284",
            "source_url": "https://item.taobao.com/item.htm?id=7823910284",
            "title": "Apple iPhone 16 Pro Max 256GB 沙漠钛金属",
            "image_url": "https://img.alicdn.com/bao/uploaded/i4/example.jpg",
            "price": 9199.0,
            "rating": 4.9,
            "rating_count": 52800,
            "sales": 18000,
            "location": "上海",
            "tags": ["天猫", "正品保障", "花呗分期"],
            "extra": {
                "shop_name": "Apple官方旗舰店",
                "shop_rating": 4.9,
                "original_price": 9999.0,
                "coupon": "满8000减800",
                "shipping_free": True,
                "platform_label": "天猫好物",
            },
        },
        {
            "id": "taobao_product_6610283746",
            "source_url": "https://item.taobao.com/item.htm?id=6610283746",
            "title": "iPhone 16 Pro Max 二手95新 256G",
            "image_url": "https://img.alicdn.com/bao/uploaded/i4/example2.jpg",
            "price": 6850.0,
            "rating": 4.5,
            "rating_count": 870,
            "sales": 420,
            "location": "广州",
            "tags": ["二手", "验机保障"],
            "extra": {
                "shop_name": "靓机数码专营",
                "shop_rating": 4.6,
                "original_price": None,
                "coupon": None,
                "shipping_free": False,
                "platform_label": "精选好店",
            },
        },
    ],
    ("ctrip", "hotel"): [
        {
            "id": "ctrip_hotel_102839571",
            "source_url": "https://hotels.ctrip.com/hotels/102839571.html",
            "title": "香港半岛酒店",
            "image_url": "https://dimg04.c-ctrip.com/images/hotel/example.jpg",
            "price": 2850.0,
            "rating": 4.8,
            "rating_count": 3726,
            "sales": None,
            "location": "九龙尖沙咀梳士巴利道22号",
            "tags": ["五星级", "海景", "SPA"],
            "extra": {
                "star_level": 5,
                "check_in": "15:00",
                "check_out": "11:00",
                "breakfast_included": True,
                "room_type": "豪华海景大床房",
                "distance_to_center_km": 1.2,
                "facilities": ["游泳池", "健身房", "SPA", "商务中心"],
            },
        },
        {
            "id": "ctrip_hotel_209183047",
            "source_url": "https://hotels.ctrip.com/hotels/209183047.html",
            "title": "香港逸东酒店",
            "image_url": "https://dimg04.c-ctrip.com/images/hotel/example2.jpg",
            "price": 1280.0,
            "rating": 4.6,
            "rating_count": 2108,
            "sales": None,
            "location": "香港九龙弥敦道380号",
            "tags": ["地铁附近", "家庭友好"],
            "extra": {
                "star_level": 4,
                "check_in": "14:00",
                "check_out": "12:00",
                "breakfast_included": False,
                "room_type": "高级双床房",
                "distance_to_center_km": 2.4,
                "facilities": ["健身房", "餐厅"],
            },
        },
    ],
    ("xiaohongshu", "content"): [
        {
            "id": "xiaohongshu_content_note_abc123",
            "source_url": "https://www.xiaohongshu.com/explore/abc123",
            "title": "香港三天两晚酒店美食路线全整理",
            "image_url": "https://sns-webpic.xhscdn.com/example.jpg",
            "price": None,
            "rating": None,
            "rating_count": None,
            "sales": None,
            "location": "中国香港",
            "tags": ["香港攻略", "酒店推荐", "美食"],
            "extra": {
                "author": "旅行薯",
                "author_id": "xhs_839201",
                "likes": 5312,
                "collects": 4280,
                "comments": 219,
                "publish_date": "2026-03-14",
                "content_summary": "覆盖尖沙咀、铜锣湾和中环三大片区，含酒店和餐厅推荐。",
                "mentioned_items": ["香港半岛酒店", "逸东酒店", "华嫂冰室"],
            },
        },
        {
            "id": "xiaohongshu_content_note_def456",
            "source_url": "https://www.xiaohongshu.com/explore/def456",
            "title": "iPhone 16 Pro Max 到底怎么买最划算",
            "image_url": "https://sns-webpic.xhscdn.com/example2.jpg",
            "price": None,
            "rating": None,
            "rating_count": None,
            "sales": None,
            "location": "上海",
            "tags": ["手机推荐", "淘宝比价"],
            "extra": {
                "author": "数码阿杰",
                "author_id": "xhs_102100",
                "likes": 2100,
                "collects": 1660,
                "comments": 98,
                "publish_date": "2026-03-20",
                "content_summary": "总结了国补、以旧换新和第三方店铺价格差异。",
                "mentioned_items": ["iPhone 16 Pro Max", "Apple官方旗舰店"],
            },
        },
    ],
}


class MockAdapterConnector(BaseConnector):
    async def _fetch_adapter(
        self,
        query: str,
        adapter_name: str,
        adapter_config: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        errors: List[str] = []
        if adapter_name != "mock":
            errors.append(f"adapter '{adapter_name}' is not configured; falling back to mock data")
        records = MOCK_DATA.get((self.platform.value, self.category.value), [])
        filtered = _filter_records(records, query)
        if not filtered:
            errors.append(f"no mock records matched query='{query}'")
        return filtered, errors


class TaobaoConnector(MockAdapterConnector):
    platform = Platform.TAOBAO
    category = Category.PRODUCT


class CtripConnector(MockAdapterConnector):
    platform = Platform.CTRIP
    category = Category.HOTEL


class MeituanConnector(BaseConnector):
    platform = Platform.MEITUAN

    def __init__(self, category: Category = Category.ATTRACTION) -> None:
        self.category = category
        super().__init__()

    async def _fetch_adapter(
        self,
        query: str,
        adapter_name: str,
        adapter_config: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        if adapter_name not in {"skill", "mttravel", "mock"}:
            return [], [f"adapter '{adapter_name}' is not configured for meituan"]

        from modules.data_ingest.adapters.meituan_travel import (
            meituan_output_to_record,
            run_meituan_skill,
        )

        city = str(
            adapter_config.get("city")
            or adapter_config.get("location")
            or adapter_config.get("to_city")
            or adapter_config.get("destination")
            or adapter_config.get("from_city")
            or ""
        ).strip()
        if not city:
            return [], ["provider_config missing required location for meituan connector"]
        timeout = float(adapter_config.get("timeout", 120.0))

        try:
            result = await run_meituan_skill(
                query=query,
                city=city,
                timeout=timeout,
                env=adapter_config.get("env"),
            )
        except Exception as e:
            return [], [str(e)]

        if not result.get("success"):
            error = result.get("error") or "meituan skill failed"
            return [], [str(error)]

        output = str(result.get("output") or "").strip()
        if not output:
            return [], ["meituan skill returned empty output"]

        return [meituan_output_to_record(query, self.category.value, result)], []


class XiaohongshuConnector(MockAdapterConnector):
    platform = Platform.XIAOHONGSHU
    category = Category.CONTENT

    async def _fetch_adapter(
        self,
        query: str,
        adapter_name: str,
        adapter_config: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        if adapter_name == "mediacrawler":
            return await self._fetch_via_mediacrawler(query, adapter_config)
        return await super()._fetch_adapter(query, adapter_name, adapter_config)

    async def _fetch_via_mediacrawler(
        self,
        query: str,
        adapter_config: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        from modules.data_ingest.adapters.mediacrawler import run_mediacrawler
        
        mode = adapter_config.get("mode", "search")
        if mode == "search" and not query and not adapter_config.get("keywords"):
            return [], ["query or keywords is required for search mode"]
            
        try:
            result = await run_mediacrawler(
                mode=mode,
                note_url=adapter_config.get("note_url"),
                keywords=adapter_config.get("keywords") or query,
                save_data_option=adapter_config.get("save_data_option", "json"),
                get_comment=adapter_config.get("get_comment", False),
                headless=adapter_config.get("headless", True),
                login_type=adapter_config.get("login_type", "qrcode"),
                timeout=adapter_config.get("timeout", 300.0),
            )
        except Exception as e:
            return [], [str(e)]

        if not result.get("success"):
            return [], [result.get("error") or "MediaCrawler failed"]

        # Parse output to get files
        try:
            summary = json.loads(result["output"])
            # For now, we just return a single record containing the summary to preserve the CLIResult behavior
            # In the future, this should read the actual data files and parse them into Records
            record = {
                "id": f"xhs_batch_{time.time()}",
                "title": f"Xiaohongshu {mode} result",
                "source_url": adapter_config.get("note_url", ""),
                "extra": {
                    "summary": summary,
                    "cli_output": result["output"],
                    "cli_error": result["error"],
                    "cli_exit_code": result["exit_code"],
                }
            }
            return [record], []
        except Exception as e:
            return [], [f"Failed to parse MediaCrawler output: {e}"]


class WeatherConnector(BaseConnector):
    platform = Platform.WEATHER
    category = Category.FORECAST

    async def _fetch_adapter(
        self,
        query: str,
        adapter_name: str,
        adapter_config: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[str]]:
        if adapter_name == "mock":
            place_name = str(adapter_config.get("location") or adapter_config.get("canonical_name") or "mock-location")
            records: List[Dict[str, Any]] = []
            for index, date in enumerate(["2026-04-24", "2026-04-25", "2026-04-26"]):
                records.append(
                    {
                        "id": f"weather_forecast_{place_name}_{date}",
                        "source_url": "https://example.com/mock-weather",
                        "title": f"{place_name} {date} 天气预报",
                        "location": place_name,
                        "tags": ["weather", "forecast", "mock"],
                        "extra": {
                            "date": date,
                            "temperature_max": 24 + index,
                            "temperature_min": 16 + index,
                            "precipitation_probability_max": 20 + index * 10,
                            "wind_speed_10m_max": 12 + index,
                            "weather_code": 1 + index,
                            "provider": "mock-weather",
                        },
                    }
                )
            return records, []

        if adapter_name not in {"open_meteo", "http_open_meteo", "mock"}:
            return [], [f"adapter '{adapter_name}' is not configured for weather"]

        raw_location_query = str(
            adapter_config.get("location")
            or adapter_config.get("canonical_name")
            or ""
        ).strip()
        location_query = raw_location_query
        forecast_day_index = _int_or_none(adapter_config.get("forecast_day_index"))
        requested_days = _int_or_none(adapter_config.get("forecast_days")) or 3
        if forecast_day_index is not None:
            requested_days = max(requested_days, forecast_day_index + 1)
        forecast_days = max(1, min(requested_days, 7))
        start_date = str(adapter_config.get("start_date") or "").strip()
        end_date = str(adapter_config.get("end_date") or "").strip()
        timezone = str(adapter_config.get("timezone") or "Asia/Shanghai")
        resolved_latitude = _float_or_none(adapter_config.get("latitude"))
        resolved_longitude = _float_or_none(adapter_config.get("longitude"))

        async with httpx.AsyncClient(timeout=20.0) as client:
            if resolved_latitude is not None and resolved_longitude is not None:
                latitude = resolved_latitude
                longitude = resolved_longitude
                place_name = str(
                    adapter_config.get("canonical_name")
                    or adapter_config.get("location")
                    or location_query
                )
                country = str(adapter_config.get("country") or "")
            else:
                if not location_query:
                    return [], ["provider_config missing required geo resolver output for weather connector"]
                results = await _open_meteo_geocode(client, location_query)
                if not results:
                    raise ValueError(f"no weather location matched query='{location_query}'")

                location = _select_open_meteo_location(location_query, results)
                if not location:
                    raise ValueError(
                        f"weather location match for query='{location_query}' was ambiguous or low confidence"
                    )
                latitude = location["latitude"]
                longitude = location["longitude"]
                place_name = location.get("name") or location_query
                country = location.get("country", "")

            forecast_params = {
                    "latitude": latitude,
                    "longitude": longitude,
                    "daily": ",".join(
                        [
                            "weather_code",
                            "temperature_2m_max",
                            "temperature_2m_min",
                            "precipitation_probability_max",
                            "wind_speed_10m_max",
                        ]
                    ),
                    "timezone": timezone,
                }
            if start_date and end_date:
                forecast_params["start_date"] = start_date
                forecast_params["end_date"] = end_date
            else:
                forecast_params["forecast_days"] = forecast_days
            forecast_response = await client.get(
                "https://api.open-meteo.com/v1/forecast",
                params=forecast_params,
            )
            forecast_response.raise_for_status()
            payload = forecast_response.json()

        daily = payload.get("daily") or {}
        dates = daily.get("time") or []
        max_temps = daily.get("temperature_2m_max") or []
        min_temps = daily.get("temperature_2m_min") or []
        precipitation = daily.get("precipitation_probability_max") or []
        wind_speeds = daily.get("wind_speed_10m_max") or []
        weather_codes = daily.get("weather_code") or []

        records: List[Dict[str, Any]] = []
        for index, date in enumerate(dates):
            records.append(
                {
                    "id": f"weather_forecast_{place_name}_{date}",
                    "source_url": (
                        "https://open-meteo.com/en/docs"
                        f"?latitude={latitude}&longitude={longitude}"
                    ),
                    "title": f"{place_name} {date} 天气预报",
                    "location": f"{place_name}{f', {country}' if country else ''}",
                    "tags": ["weather", "forecast", timezone],
                    "extra": {
                        "date": date,
                        "temperature_max": max_temps[index] if index < len(max_temps) else None,
                        "temperature_min": min_temps[index] if index < len(min_temps) else None,
                        "precipitation_probability_max": (
                            precipitation[index] if index < len(precipitation) else None
                        ),
                        "wind_speed_10m_max": wind_speeds[index] if index < len(wind_speeds) else None,
                        "weather_code": weather_codes[index] if index < len(weather_codes) else None,
                        "latitude": latitude,
                        "longitude": longitude,
                        "provider": "open-meteo",
                    },
                }
            )

        return records, []


async def _open_meteo_geocode(
    client: httpx.AsyncClient, location_query: str
) -> list[dict[str, Any]]:
    geo_response = await client.get(
        "https://geocoding-api.open-meteo.com/v1/search",
        params={
            "name": location_query,
            "count": 10,
            "language": "zh",
            "format": "json",
        },
    )
    geo_response.raise_for_status()
    geo_payload = geo_response.json()
    results = geo_payload.get("results") or []
    return results if isinstance(results, list) else []


def _select_open_meteo_location(
    location_query: str, results: list[dict[str, Any]]
) -> dict[str, Any] | None:
    normalized_query = str(location_query or "").strip().lower()
    if not normalized_query:
        return None
    exact = [
        item
        for item in results
        if str(item.get("name") or "").strip().lower() == normalized_query
    ]
    if not results:
        return None

    ranked_all = sorted(
        results,
        key=lambda item: (
            int(item.get("population") or 0),
            _feature_rank(str(item.get("feature_code") or "")),
        ),
        reverse=True,
    )
    selected = ranked_all[0]
    if exact:
        ranked_exact = sorted(
            exact,
            key=lambda item: (
                int(item.get("population") or 0),
                _feature_rank(str(item.get("feature_code") or "")),
            ),
            reverse=True,
        )
        exact_top = ranked_exact[0]
        exact_population = int(exact_top.get("population") or 0)
        overall_population = int(selected.get("population") or 0)
        if exact_population >= max(1, overall_population // 2):
            selected = exact_top
    if _is_low_confidence_open_meteo_location(selected):
        return None
    return selected


def _feature_rank(feature_code: str) -> int:
    code = feature_code.upper()
    if code == "PPLC":
        return 4
    if code == "PPLA":
        return 3
    if code.startswith("PPLA"):
        return 2
    if code.startswith("PPL"):
        return 1
    return 0


def _is_low_confidence_open_meteo_location(location: dict[str, Any]) -> bool:
    feature_code = str(location.get("feature_code") or "").upper()
    population = int(location.get("population") or 0)
    if population > 0:
        return False
    return feature_code in {"PPL", "PPLX"} or not feature_code


def _float_or_none(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
