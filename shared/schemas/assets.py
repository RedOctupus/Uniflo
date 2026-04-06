from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class WorkflowTemplate(BaseModel):
    template_id: str
    name: str
    description: str
    category: str
    tags: List[str] = Field(default_factory=list)
    source_type: str
    definition_json: Dict[str, Any]
    created_from_task_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class UserWorkflowAsset(BaseModel):
    asset_id: str
    template_id: str
    user_id: str
    display_name: str
    status: str = "active"
    installed_from_market_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class UserSkillAsset(BaseModel):
    asset_id: str
    skill_id: str
    user_id: str
    display_name: str
    installed_from_market_id: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
