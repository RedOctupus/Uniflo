from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MarketItem(BaseModel):
    market_id: str
    item_type: str  # "second_level_skill" or "skill"
    source_second_level_skill_id: Optional[str] = None
    source_skill_id: Optional[str] = None
    name: str
    description: str
    category: str
    tags: List[str] = Field(default_factory=list)
    publisher: str
    published_at: datetime = Field(default_factory=utc_now)
    status: str = "published"
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
