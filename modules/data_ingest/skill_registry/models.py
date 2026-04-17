from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional, List

from pydantic import BaseModel, Field


class SkillStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    DEPRECATED = "deprecated"


class SkillManifest(BaseModel):
    skill_id: str
    name: str
    platform: str
    category: str
    version: str = "1.0.0"
    created_at: str
    updated_at: str
    status: SkillStatus = SkillStatus.ACTIVE
    entrypoint: str = "skill.json"
    output_schema: str = "DataResult@v1"
    input_schema: Dict[str, Any] = Field(default_factory=dict)
    workflow_compatible: bool = True
    description: str = ""
    adapter_name: str = "mock"
    source_type: str = "local_factory"
    source_ref: str = ""
    installed_at: Optional[str] = None
    installed_by: str = ""
    skill_dir: Optional[str] = None


class SkillBundle(BaseModel):
    manifest: SkillManifest
    skill_markdown: str
    skill_definition: Dict[str, Any]
    adapter_config: Dict[str, Any] = Field(default_factory=dict)
    skill_path: Optional[Path] = None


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


ParsedSkill.model_rebuild()


def utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )
