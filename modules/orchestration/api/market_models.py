from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from shared.schemas.market import MarketItem


class PublishRequest(BaseModel):
    asset_id: str
    item_type: str  # "second_level_skill" or "skill"
    name: str
    description: str
    category: str
    tags: List[str] = Field(default_factory=list)


class InstallRequest(BaseModel):
    market_id: str


class MarketItemResponse(MarketItem):
    installed: bool = False


class ListMarketItemsResponse(BaseModel):
    items: List[MarketItemResponse]
