"""Structured models for parsed Skills and execution reports (OpenManus skill engine)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SkillParameterSpec(BaseModel):
    """Declarative input for a Skill (from JSON block or front matter)."""

    name: str
    description: str = ""
    type: str = "string"  # informational; execution uses string substitution
    default_value: Optional[str] = None


class SkillStepSpec(BaseModel):
    """One executable unit: maps to a registered OpenManus tool name."""

    id: str = ""
    tool: str = Field(..., description="Registry tool name, e.g. python_execute")
    args: Dict[str, Any] = Field(default_factory=dict)
    description: str = ""


class ParsedSkill(BaseModel):
    """Result of parsing SKILL.md: metadata + optional machine-readable plan."""

    name: str = ""
    description: str = ""
    parameters: List[SkillParameterSpec] = Field(default_factory=list)
    steps: List[SkillStepSpec] = Field(default_factory=list)
    # When True, engine may synthesize steps from ```bash``` fences (fallback).
    fallback_cli: bool = False
    raw_markdown: str = ""


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"


class StepRunRecord(BaseModel):
    step_id: str
    tool: str
    status: StepStatus
    output: Optional[str] = None
    error: Optional[str] = None


class ExecutionReport(BaseModel):
    """Full run log for workspace persistence and agent consumption."""

    run_id: str
    skill_name: str = ""
    inputs: Dict[str, Any] = Field(default_factory=dict)
    steps: List[StepRunRecord] = Field(default_factory=list)
    success: bool = False
    summary: str = ""
    result_path: str = ""  # workspace-relative path to saved JSON
