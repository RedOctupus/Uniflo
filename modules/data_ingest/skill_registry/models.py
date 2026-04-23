from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Optional, List

from pydantic import BaseModel, Field, field_validator


class SkillStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    DEPRECATED = "deprecated"


class SkillCapabilityManifest(BaseModel):
    domains: List[str] = Field(default_factory=list)
    resources: List[str] = Field(default_factory=list)
    intents: List[str] = Field(default_factory=list)
    executable_modes: List[str] = Field(default_factory=list)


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
    capabilities: Optional[SkillCapabilityManifest] = None
    source_type: str = "local_factory"
    source_ref: str = ""
    installed_at: Optional[str] = None
    installed_by: str = ""
    skill_dir: Optional[str] = None

    @field_validator("capabilities", mode="before")
    @classmethod
    def _coerce_legacy_capabilities(cls, value: Any) -> Any:
        if isinstance(value, SkillCapabilityManifest) or value is None:
            return value
        if isinstance(value, dict):
            return value
        if isinstance(value, list):
            entries = [str(item).strip() for item in value if str(item).strip()]
            domains: list[str] = []
            resources: list[str] = []
            intents: list[str] = []
            for entry in entries:
                intents.append(entry)
                parts = [part for part in entry.split(".") if part]
                if len(parts) >= 1 and parts[0] not in domains:
                    domains.append(parts[0])
                if len(parts) >= 2 and parts[1] not in resources:
                    resources.append(parts[1])
                if len(parts) >= 3 and parts[-1] not in intents:
                    intents.append(parts[-1])
            return {
                "domains": domains,
                "resources": resources,
                "intents": intents,
                "executable_modes": ["single_skill_run"],
            }
        return value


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
