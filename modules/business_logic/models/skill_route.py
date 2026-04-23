from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field

from shared.schemas.run import (
    SkillSelectionCandidateSummary,
    SkillSelectionFailureCategory,
)


class SkillCandidate(BaseModel):
    """Candidate skill selection result for executor consumption."""

    skill_id: str
    score: float = 0.0
    reason: str
    executable: bool = True
    supported_needs: list[str] = Field(default_factory=list)
    capabilities_declared: bool = False
    coverage_count: int = 0
    requested_needs_count: int = 0
    source_type: str = ""


class SkillRoutingDecision(BaseModel):
    """Structured skill-router output."""

    candidates: list[SkillCandidate] = Field(default_factory=list)


class SkillSelectionInput(BaseModel):
    """Bounded selector input built from run-owned planning context."""

    goal: str
    plan_summary: Optional[str] = None
    plan_steps: list[str] = Field(default_factory=list)
    normalized_goal: Optional[str] = None
    domain: str = "general"
    resource_needs: list[str] = Field(default_factory=list)
    constraints: dict[str, Any] = Field(default_factory=dict)
    missing_info: list[str] = Field(default_factory=list)
    shared_context_summary: dict[str, Any] = Field(default_factory=dict)


class SkillSelectionOutcome(BaseModel):
    """Single-skill selector outcome scoped to the current plan context."""

    selected: bool = False
    selected_skill_id: Optional[str] = None
    failure_category: Optional[SkillSelectionFailureCategory] = None
    reason_summary: str
    candidate_summaries: list[SkillSelectionCandidateSummary] = Field(
        default_factory=list
    )
