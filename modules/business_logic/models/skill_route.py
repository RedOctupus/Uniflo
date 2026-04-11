from __future__ import annotations

from pydantic import BaseModel, Field


class SkillCandidate(BaseModel):
    """Candidate skill selection result for executor consumption."""

    skill_id: str
    score: float = 0.0
    reason: str
    executable: bool = True


class SkillRoutingDecision(BaseModel):
    """Structured skill-router output."""

    candidates: list[SkillCandidate] = Field(default_factory=list)
