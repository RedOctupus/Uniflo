"""Structured models for parsed Skills and execution reports (OpenManus skill engine)."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SkillParameterSpec(BaseModel):
    name: str
    description: str = ""
    type: str = "string"
    default_value: Optional[str] = None


class SkillStepSpec(BaseModel):
    id: str = ""
    tool: str = Field(..., description="Registry tool name, e.g. python_execute")
    args: Dict[str, Any] = Field(default_factory=dict)
    description: str = ""


class ParsedSkill(BaseModel):
    name: str = ""
    description: str = ""
    parameters: List[SkillParameterSpec] = Field(default_factory=list)
    steps: List[SkillStepSpec] = Field(default_factory=list)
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
    run_id: str
    skill_name: str = ""
    inputs: Dict[str, Any] = Field(default_factory=dict)
    steps: List[StepRunRecord] = Field(default_factory=list)
    success: bool = False
    summary: str = ""
    result_path: str = ""
