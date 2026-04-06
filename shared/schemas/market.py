from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime

class MarketItem(BaseModel):
    market_id: str
    item_type: str  # "app" or "skill"
    source_template_id: Optional[str] = None
    source_skill_id: Optional[str] = None
    name: str
    description: str
    category: str
    tags: List[str] = Field(default_factory=list)
    publisher: str
    published_at: datetime = Field(default_factory=datetime.utcnow)
    status: str = "published"
    metadata_json: Dict[str, Any] = Field(default_factory=dict)
