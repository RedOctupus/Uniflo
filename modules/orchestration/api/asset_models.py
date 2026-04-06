from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from shared.schemas.assets import UserSkillAsset, UserWorkflowAsset, WorkflowTemplate


class SaveWorkflowRequest(BaseModel):
    task_id: str
    name: str
    description: str
    category: str
    tags: List[str] = Field(default_factory=list)


class AssetResponse(BaseModel):
    status: str = "success"
    asset_id: str


class ListWorkflowAssetsResponse(BaseModel):
    items: List[UserWorkflowAsset]


class ListSkillAssetsResponse(BaseModel):
    items: List[UserSkillAsset]
