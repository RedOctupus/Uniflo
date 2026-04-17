from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class Platform(str, Enum):
    TAOBAO = "taobao"
    JD = "jd"
    CTRIP = "ctrip"
    MEITUAN = "meituan"
    XIAOHONGSHU = "xiaohongshu"
    WEATHER = "weather"


class Category(str, Enum):
    PRODUCT = "product"
    SHOP = "shop"
    FOOD = "food"
    LEISURE = "leisure"
    HOTEL = "hotel"
    ATTRACTION = "attraction"
    CONTENT = "content"
    FORECAST = "forecast"


class Record(BaseModel):
    id: str
    source_url: str
    title: str
    image_url: Optional[str] = None
    price: Optional[float] = None
    currency: str = "CNY"
    rating: Optional[float] = None
    rating_count: Optional[int] = None
    sales: Optional[int] = None
    location: Optional[str] = None
    tags: List[str] = Field(default_factory=list)
    extra: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("rating")
    @classmethod
    def rating_in_range(cls, value: Optional[float]) -> Optional[float]:
        if value is None:
            return value
        return max(0.0, min(5.0, value))


class DataResult(BaseModel):
    batch_id: str
    query: str
    platform: Platform
    category: Category
    fetched_at: str
    ttl_seconds: int
    is_cached: bool
    total: int
    records: List[Record] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def sync_total(self) -> "DataResult":
        self.total = len(self.records)
        return self


class FetchContext(BaseModel):
    ttl_seconds: int = 1800
    force_refresh: bool = False
    max_retries: int = 2
    min_interval_seconds: float = 0.0
    adapter_name: str = "mock"
    adapter_config: Dict[str, Any] = Field(default_factory=dict)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )
