from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from shared.schemas.personal_space import (
    ExecutePersonalAssetRequest,
    SavePersonalAssetRequest,
    UpdatePersonalAssetRequest,
)
from shared.schemas.assets import (
    SecondLevelSkillAsset,
    SecondLevelSkillTemplate,
    UserSkillAsset,
    UserWorkflowAsset,
    WorkflowTemplate,
)


class SaveWorkflowRequest(BaseModel):
    task_id: str
    name: str
    description: str
    category: str
    tags: List[str] = Field(default_factory=list)


class SaveSecondLevelSkillRequest(BaseModel):
    run_id: str
    name: str
    description: str
    category: str
    tags: List[str] = Field(default_factory=list)


class AssetResponse(BaseModel):
    status: str = "success"
    asset_id: str


class SecondLevelSkillAssetResponse(BaseModel):
    status: str = "success"
    asset_id: str
    second_level_skill_id: str


class ListWorkflowAssetsResponse(BaseModel):
    items: List[UserWorkflowAsset]


class SecondLevelSkillAssetDetail(BaseModel):
    # Asset info
    asset_id: str
    second_level_skill_id: str
    user_id: str
    display_name: str
    status: str
    installed_from_market_id: Optional[str] = None
    asset_created_at: Any

    # Template info
    name: str
    description: str
    category: str
    tags: List[str]
    source_run_id: Optional[str] = None
    input_contract_summary: Dict[str, Any]
    output_contract_summary: Dict[str, Any]
    dependency_summary: Dict[str, Any]
    definition_summary: Dict[str, Any]
    template_created_at: Any


class ListSecondLevelSkillAssetsResponse(BaseModel):
    items: List[SecondLevelSkillAssetDetail]


class SecondLevelSkillAssetDetailResponse(BaseModel):
    ok: bool = True
    data: SecondLevelSkillAssetDetail


class ListSkillAssetsResponse(BaseModel):
    items: List[UserSkillAsset]


class SavePersonalSecondLevelSkillRequest(SavePersonalAssetRequest):
    pass


class UpdatePersonalSecondLevelSkillRequest(UpdatePersonalAssetRequest):
    pass


class ExecutePersonalSecondLevelSkillRequest(ExecutePersonalAssetRequest):
    pass
