from __future__ import annotations

from pydantic import BaseModel, Field


class SynthesizerOutput(BaseModel):
    """Structured synthesis output for completion/follow-up/degrade decisions."""

    done: bool
    final_answer: str
    follow_up_questions: list[str] = Field(default_factory=list)
    next_action: str = "complete"
