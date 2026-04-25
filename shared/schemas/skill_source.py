from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SkillSourceType(str, Enum):
    LOCAL = "local"
    GITHUB = "github"
    SKILLSMP = "skillsmp"
    SKILLHUB = "skillhub"
    LOCAL_FACTORY = "local_factory"


class SkillSourceState(str, Enum):
    BROWSABLE = "browsable"
    INSTALLABLE = "installable"
    RUNNABLE = "runnable"
    BLOCKED = "blocked"


class SearchResultItem(BaseModel):
    source_type: SkillSourceType
    source_ref: str
    name: str
    description: str
    github_url: Optional[str] = None
    skill_url: Optional[str] = None
    state: SkillSourceState
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SearchResultSchema(BaseModel):
    query: str
    items: List[SearchResultItem]
    meta: Dict[str, Any] = Field(default_factory=dict)


class InspectResultSchema(BaseModel):
    source_type: SkillSourceType
    source_ref: str
    name: str
    description: str
    github_url: Optional[str] = None
    skill_url: Optional[str] = None
    download_url: Optional[str] = None
    state: SkillSourceState
    tags: List[str] = Field(default_factory=list)
    publisher: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class InstallResultSchema(BaseModel):
    source_type: SkillSourceType
    source_ref: str
    skill_id: str
    installed_path: str
    state: SkillSourceState
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class EligibilityCheckSchema(BaseModel):
    source_type: SkillSourceType
    source_ref: str
    is_runnable: bool
    state: SkillSourceState
    missing_dependencies: List[str] = Field(default_factory=list)
    errors: List[str] = Field(default_factory=list)
