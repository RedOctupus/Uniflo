from typing import Any, Dict, List

from pydantic import BaseModel, Field


class NormalizedResult(BaseModel):
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    grouped_records: Dict[str, List[Dict[str, Any]]] = Field(default_factory=dict)
    total_records: int = 0
