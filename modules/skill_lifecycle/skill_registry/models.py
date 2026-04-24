from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from shared.schemas.skill_manifest import (
    SkillCapabilityManifest,
    SkillManifest,
    SkillStatus,
)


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
