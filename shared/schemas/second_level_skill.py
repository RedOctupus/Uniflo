from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from shared.schemas.skill_acquisition import SkillAcquisitionResult
from shared.schemas.skill_manifest import SkillManifest
from shared.schemas.run import ArtifactRef, AuditRelationRef


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SecondLevelSkillStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    DISABLED = "disabled"


class SecondLevelExecutionPolicyMode(str, Enum):
    SINGLE_FIRST_LEVEL_SKILL = "single_first_level_skill"


class SecondLevelFailureStage(str, Enum):
    CONTRACT_VALIDATION_FAILED = "contract_validation_failed"
    FIRST_LEVEL_VALIDATION_FAILED = "first_level_validation_failed"
    PERSISTENCE_FAILED = "persistence_failed"
    DEFINITION_LOAD_FAILED = "definition_load_failed"
    INPUT_VALIDATION_FAILED = "input_validation_failed"
    EXECUTION_FAILED = "execution_failed"
    AUDIT_WRITE_FAILED = "audit_write_failed"


class SecondLevelFirstLevelSkillRef(BaseModel):
    skill_id: str
    name: str = ""
    platform: str = ""
    category: str = ""
    source_type: str = ""
    source_ref: str = ""
    runnable: bool = True
    acquisition_status: str = ""


class SecondLevelExecutionPolicy(BaseModel):
    mode: SecondLevelExecutionPolicyMode = (
        SecondLevelExecutionPolicyMode.SINGLE_FIRST_LEVEL_SKILL
    )
    allow_auto_orchestration: bool = False
    allow_multi_skill_pipeline: bool = False

    @model_validator(mode="after")
    def _enforce_minimum_policy(self) -> "SecondLevelExecutionPolicy":
        if self.mode != SecondLevelExecutionPolicyMode.SINGLE_FIRST_LEVEL_SKILL:
            raise ValueError("P2-3 only supports single_first_level_skill policy")
        if self.allow_auto_orchestration or self.allow_multi_skill_pipeline:
            raise ValueError("P2-3 does not allow orchestration or multi-skill pipelines")
        return self


class SecondLevelSourceRefs(BaseModel):
    source_run_id: Optional[str] = None
    source_acquisition_status: str = ""
    source_acquisition_ref: str = ""
    assembly_goal: str = ""


class SecondLevelInputContract(BaseModel):
    required: List[str] = Field(default_factory=lambda: ["query"])
    schema_summary: Dict[str, Any] = Field(default_factory=dict)


class SecondLevelOutputContract(BaseModel):
    model_config = ConfigDict(populate_by_name=True, serialize_by_alias=True)

    schema_: str = Field(default="DataResult@v1", alias="schema")
    summary: Dict[str, Any] = Field(default_factory=dict)


class SecondLevelSkillDefinition(BaseModel):
    second_level_skill_id: str
    name: str
    description: str
    user_goal: str
    intent: str = ""
    first_level_skill_refs: List[SecondLevelFirstLevelSkillRef]
    input_contract: SecondLevelInputContract = Field(
        default_factory=SecondLevelInputContract
    )
    output_contract: SecondLevelOutputContract = Field(
        default_factory=SecondLevelOutputContract
    )
    execution_policy: SecondLevelExecutionPolicy = Field(
        default_factory=SecondLevelExecutionPolicy
    )
    source_refs: SecondLevelSourceRefs = Field(default_factory=SecondLevelSourceRefs)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    created_by: str = "system"
    status: SecondLevelSkillStatus = SecondLevelSkillStatus.ACTIVE

    @model_validator(mode="after")
    def _enforce_single_ref(self) -> "SecondLevelSkillDefinition":
        if len(self.first_level_skill_refs) != 1:
            raise ValueError("P2-3 second-level skills must reference exactly one first-level skill")
        return self


class SecondLevelSkillAssemblyRequest(BaseModel):
    name: str
    description: str
    user_goal: str
    intent: str = ""
    first_level_skill_ids: List[str] = Field(default_factory=list)
    acquisition_result: Optional[SkillAcquisitionResult] = None
    input_contract: SecondLevelInputContract = Field(
        default_factory=SecondLevelInputContract
    )
    output_contract: SecondLevelOutputContract = Field(
        default_factory=SecondLevelOutputContract
    )
    execution_policy: SecondLevelExecutionPolicy = Field(
        default_factory=SecondLevelExecutionPolicy
    )
    created_by: str = "system"
    source_run_id: Optional[str] = None

    @field_validator("name", "user_goal")
    @classmethod
    def _required_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("field is required")
        return text


class SecondLevelSkillAssemblyResult(BaseModel):
    status: str = "assembled"
    definition: SecondLevelSkillDefinition
    definition_path: str
    first_level_manifest: SkillManifest


class SecondLevelSkillExecutionRequest(BaseModel):
    second_level_skill_id: str
    inputs: Dict[str, Any] = Field(default_factory=dict)
    user_id: Optional[str] = None
    source_run_id: Optional[str] = None

    @field_validator("second_level_skill_id")
    @classmethod
    def _id_required(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("second_level_skill_id is required")
        return text


class SecondLevelSkillExecutionResult(BaseModel):
    status: str = "completed"
    second_level_skill_id: str
    run_id: str
    first_level_skill_id: str
    artifact_refs: List[ArtifactRef] = Field(default_factory=list)
    audit_relation_refs: List[AuditRelationRef] = Field(default_factory=list)
    output_summary: Dict[str, Any] = Field(default_factory=dict)
    skill_execution_report_path: str = ""


class SecondLevelSkillFailure(BaseModel):
    status: str = "failed"
    stage: SecondLevelFailureStage
    error_code: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    recoverable: bool = False
    run_id: Optional[str] = None
