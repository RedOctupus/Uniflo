from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ExecutionResult(BaseModel):
    """Structured executor output with uniform status and payload."""

    success: bool
    error_code: str | None = None
    summary: str
    payload: dict[str, Any] = Field(default_factory=dict)
