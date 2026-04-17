from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class PlannerOutput(BaseModel):
    """Structured planner output for role-layered execution."""

    goal: str
    domain: str
    resource_needs: list[str] = Field(default_factory=list)
    constraints: dict[str, Any] = Field(default_factory=dict)
    missing_info: list[str] = Field(default_factory=list)
