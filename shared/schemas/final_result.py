from typing import Any, Dict, List

from pydantic import BaseModel, Field


class FinalResult(BaseModel):
    request: str = ""
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    total_records: int = 0
    grouped_records: Dict[str, List[Dict[str, Any]]] = Field(default_factory=dict)
    summary: str = ""
