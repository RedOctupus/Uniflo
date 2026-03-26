from __future__ import annotations

import asyncio
import hashlib
import json
import time
from abc import ABC, abstractmethod
from copy import deepcopy
from typing import Any, Dict, Iterable, List, Tuple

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


def _filter_records(records: Iterable[Dict[str, Any]], query: str) -> List[Dict[str, Any]]:
    items = list(records)
    q = query.strip().lower()
    if not q:
        return [deepcopy(item) for item in items]
    out = []
    for record in items:
        blob = json.dumps(record, ensure_ascii=False).lower()
        if q in blob:
            out.append(deepcopy(record))
    if out:
        return out
    if items:
        return [deepcopy(items[0])]
    return []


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


class XiaohongshuConnector(MockAdapterConnector):
    platform = Platform.XIAOHONGSHU
    category = Category.CONTENT
