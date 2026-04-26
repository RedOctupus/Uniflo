from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from shared.schemas.second_level_skill import (
    SecondLevelSkillExecutionResult,
    SecondLevelSkillFailure,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PersonalAssetStatus(str, Enum):
    ACTIVE = "active"
    DISABLED = "disabled"


class PersonalAssetFailureStage(str, Enum):
    CONTRACT_VALIDATION_FAILED = "contract_validation_failed"
    SECOND_LEVEL_VALIDATION_FAILED = "second_level_validation_failed"
    ASSET_NOT_FOUND = "asset_not_found"
    ASSET_INACTIVE = "asset_inactive"
    PERSISTENCE_FAILED = "persistence_failed"
    EXECUTION_FAILED = "execution_failed"


class PersonalSpaceSecondLevelSkillAsset(BaseModel):
    asset_id: str
    user_id: str
    display_name: str
    description: str = ""
    tags: List[str] = Field(default_factory=list)
    status: PersonalAssetStatus = PersonalAssetStatus.ACTIVE
    source_second_level_skill_id: str
    source_run_id: Optional[str] = None
    assembly_run_id: Optional[str] = None
    default_inputs: Dict[str, Any] = Field(default_factory=dict)
    last_successful_inputs: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @field_validator("asset_id", "user_id", "display_name", "source_second_level_skill_id")
    @classmethod
    def _required_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("field is required")
        return text


class SavePersonalAssetRequest(BaseModel):
    user_id: str
    source_second_level_skill_id: str
    display_name: str
    description: str = ""
    tags: List[str] = Field(default_factory=list)
    source_run_id: Optional[str] = None
    assembly_run_id: Optional[str] = None
    default_inputs: Dict[str, Any] = Field(default_factory=dict)
    last_successful_inputs: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("user_id", "source_second_level_skill_id", "display_name")
    @classmethod
    def _required_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("field is required")
        return text


class UpdatePersonalAssetRequest(BaseModel):
    display_name: Optional[str] = None
    description: Optional[str] = None
    tags: Optional[List[str]] = None

    @field_validator("display_name")
    @classmethod
    def _non_empty_display_name(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        text = value.strip()
        if not text:
            raise ValueError("display_name cannot be empty")
        return text


class ExecutePersonalAssetRequest(BaseModel):
    user_id: str
    asset_id: str
    inputs: Dict[str, Any] = Field(default_factory=dict)
    source_run_id: Optional[str] = None

    @field_validator("user_id", "asset_id")
    @classmethod
    def _required_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("field is required")
        return text


class PersonalAssetResult(BaseModel):
    status: str = "success"
    asset: PersonalSpaceSecondLevelSkillAsset


class PersonalAssetListResult(BaseModel):
    status: str = "success"
    items: List[PersonalSpaceSecondLevelSkillAsset] = Field(default_factory=list)


class PersonalAssetDetailResult(BaseModel):
    status: str = "success"
    asset: PersonalSpaceSecondLevelSkillAsset


class PersonalAssetExecutionResult(BaseModel):
    status: str = "success"
    asset: PersonalSpaceSecondLevelSkillAsset
    execution: SecondLevelSkillExecutionResult | SecondLevelSkillFailure


class PersonalAssetFailure(BaseModel):
    status: str = "failed"
    stage: PersonalAssetFailureStage
    error_code: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    recoverable: bool = False
