from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class WorkflowTemplate(BaseModel):
    template_id: str
    name: str
    description: str
    category: str
    tags: List[str] = Field(default_factory=list)
    source_type: str
    definition_json: Dict[str, Any]
    created_from_task_id: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class SecondLevelSkillTemplate(BaseModel):
    """
    正式业务对象：二级 Skill 模板。
    对应面向用户目标的复合能力资产模板。
    """

    second_level_skill_id: str
    name: str
    description: str
    category: str
    tags: List[str] = Field(default_factory=list)
    source_run_id: Optional[str] = None
    input_contract_summary: Dict[str, Any] = Field(default_factory=dict)
    output_contract_summary: Dict[str, Any] = Field(default_factory=dict)
    dependency_summary: Dict[str, Any] = Field(default_factory=dict)
    definition_summary: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class UserWorkflowAsset(BaseModel):
    asset_id: str
    template_id: str
    user_id: str
    display_name: str
    status: str = "active"
    installed_from_market_id: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)


class SecondLevelSkillAsset(BaseModel):
    """
    正式业务对象：二级 Skill 用户资产。
    对应用户安装或保存的具体应用实例。
    """

    asset_id: str
    second_level_skill_id: str
    user_id: str
    display_name: str
    status: str = "active"
    installed_from_market_id: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)


class UserSkillAsset(BaseModel):
    asset_id: str
    skill_id: str
    user_id: str
    display_name: str
    installed_from_market_id: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
