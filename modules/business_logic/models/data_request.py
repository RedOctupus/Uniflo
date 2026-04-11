from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class DataRequest(BaseModel):
    """Business-layer request used for routing semantic needs to concrete providers."""

    domain: str
    resource: str
    query: str
    constraints: dict[str, Any] = Field(default_factory=dict)
