from __future__ import annotations

from pydantic import BaseModel, Field


class DataRoute(BaseModel):
    """Business-layer routing decision pointing to concrete provider execution."""

    platform: str
    category: str
    adapter_name: str = "mock"
    priority: int = 100
    reason: str
    fallbacks: list["DataRoute"] = Field(default_factory=list)
