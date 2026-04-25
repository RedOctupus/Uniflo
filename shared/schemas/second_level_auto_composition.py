from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from shared.schemas.personal_space import (
    PersonalAssetFailure,
    PersonalSpaceSecondLevelSkillAsset,
)
from shared.schemas.second_level_skill import (
    SecondLevelExecutionPolicy,
    SecondLevelExecutionPolicyMode,
    SecondLevelInputContract,
    SecondLevelOutputContract,
    SecondLevelSkillDefinition,
    SecondLevelSkillExecutionResult,
    SecondLevelSkillFailure,
)
from shared.schemas.skill_acquisition import SkillAcquisitionResult
from shared.schemas.skill_source import SkillSourceType


class SecondLevelAutoCompositionStatus(str, Enum):
    COMPLETED = "completed"
    VALIDATED_NOT_SAVED = "validated_not_saved"
    SAVE_FAILED = "save_failed"
    FAILED = "failed"


class SecondLevelAutoCompositionStage(str, Enum):
    CONTRACT_VALIDATION = "contract_validation"
    PLANNING = "planning"
    FIRST_LEVEL_ACQUISITION = "first_level_acquisition"
    ASSEMBLY = "assembly"
    EXECUTION_VALIDATION = "execution_validation"
    SAVE = "save"


class SecondLevelAutoCompositionFailureStage(str, Enum):
    CONTRACT_VALIDATION_FAILED = "contract_validation_failed"
    LLM_UNAVAILABLE = "llm_unavailable"
    PLANNING_FAILED = "planning_failed"
    FIRST_LEVEL_ACQUISITION_FAILED = "first_level_acquisition_failed"
    FIRST_LEVEL_ACQUISITION_PENDING = "first_level_acquisition_pending"
    DEFINITION_INVALID = "definition_invalid"
    EXECUTION_VALIDATION_FAILED = "execution_validation_failed"
    SAVE_FAILED = "save_failed"
    CONTINUATION_INVALID = "continuation_invalid"


class SecondLevelCompositionExplanationStatus(str, Enum):
    COMPLETED = "completed"
    PENDING = "pending"
    FAILED = "failed"
    SKIPPED = "skipped"


class SecondLevelSaveDecisionStatus(str, Enum):
    SAVED = "saved"
    NOT_REQUESTED = "not_requested"
    FAILED = "failed"
    SKIPPED_DUE_TO_VALIDATION_FAILURE = "skipped_due_to_validation_failure"


class FirstLevelCompositionNeed(BaseModel):
    query: str
    platform: Optional[str] = None
    category: Optional[str] = None
    reason: str = ""
    verification_inputs: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("verification_inputs", mode="before")
    @classmethod
    def _coerce_verification_inputs(cls, value: Any) -> Dict[str, Any]:
        if value in (None, ""):
            return {}
        if isinstance(value, dict):
            return value
        return {"summary": str(value)[:240]}

    @field_validator("query")
    @classmethod
    def _query_required(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("first-level need query is required")
        return text


class SecondLevelCompositionPlan(BaseModel):
    name: str
    description: str = ""
    user_goal: str
    intent: str = ""
    rationale: str = ""
    first_level_needs: List[FirstLevelCompositionNeed]
    input_contract: SecondLevelInputContract = Field(
        default_factory=SecondLevelInputContract
    )
    output_contract: SecondLevelOutputContract = Field(
        default_factory=SecondLevelOutputContract
    )
    execution_policy: Optional[SecondLevelExecutionPolicy] = None

    @field_validator("name", "user_goal")
    @classmethod
    def _required_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("field is required")
        return text

    @field_validator("input_contract", mode="before")
    @classmethod
    def _coerce_input_contract(cls, value: Any) -> Any:
        if value in (None, ""):
            return {}
        if isinstance(value, str):
            return {"required": ["query"], "schema_summary": {"description": value[:240]}}
        return value

    @field_validator("output_contract", mode="before")
    @classmethod
    def _coerce_output_contract(cls, value: Any) -> Any:
        if value in (None, ""):
            return {}
        if isinstance(value, str):
            return {"schema": "DataResult@v1", "summary": {"description": value[:240]}}
        return value

    @field_validator("execution_policy", mode="before")
    @classmethod
    def _coerce_execution_policy(cls, value: Any) -> Any:
        if value in (None, ""):
            return None
        if isinstance(value, str):
            return None
        return value

    @model_validator(mode="after")
    def _validate_policy(self) -> "SecondLevelCompositionPlan":
        count = len(self.first_level_needs)
        if count < 1:
            raise ValueError("at least one first-level need is required")
        if self.execution_policy is None:
            mode = (
                SecondLevelExecutionPolicyMode.SINGLE_FIRST_LEVEL_SKILL
                if count == 1
                else SecondLevelExecutionPolicyMode.EXPLICIT_SEQUENTIAL_FIRST_LEVEL_SKILLS
            )
            self.execution_policy = SecondLevelExecutionPolicy(
                mode=mode,
                expected_first_level_skill_count=count,
            )
        if self.execution_policy.expected_first_level_skill_count != count:
            raise ValueError(
                "execution policy count must match first-level need count"
            )
        return self


class SecondLevelCompositionExplanationStep(BaseModel):
    stage: SecondLevelAutoCompositionStage
    status: SecondLevelCompositionExplanationStatus
    reason: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SecondLevelSaveDecision(BaseModel):
    status: SecondLevelSaveDecisionStatus
    should_save: bool = False
    asset_id: str = ""
    reason: str = ""
    failure: Optional[PersonalAssetFailure] = None


class SecondLevelAutoCompositionRequest(BaseModel):
    user_need: str
    user_id: str
    validation_inputs: Dict[str, Any] = Field(default_factory=dict)
    auto_save: bool = True
    display_name: str = ""
    description: str = ""
    tags: List[str] = Field(default_factory=list)
    allow_local_search: bool = True
    allow_remote_search: bool = True
    allow_create_fallback: bool = True
    remote_sources: List[SkillSourceType] = Field(
        default_factory=lambda: [SkillSourceType.SKILLSMP, SkillSourceType.SKILLHUB]
    )
    remote_source_ref: str = ""
    max_first_level_skills: int = 3
    source_run_id: Optional[str] = None
    continuation: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("user_need", "user_id")
    @classmethod
    def _required_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("field is required")
        return text

    @field_validator("max_first_level_skills")
    @classmethod
    def _bound_max_first_level_skills(cls, value: int) -> int:
        if value < 1:
            return 1
        if value > 5:
            return 5
        return value


class SecondLevelAutoCompositionResult(BaseModel):
    status: SecondLevelAutoCompositionStatus
    plan: SecondLevelCompositionPlan
    acquisition_results: List[SkillAcquisitionResult] = Field(default_factory=list)
    definition: SecondLevelSkillDefinition
    validation: SecondLevelSkillExecutionResult
    save_decision: SecondLevelSaveDecision
    personal_asset: Optional[PersonalSpaceSecondLevelSkillAsset] = None
    explanation: List[SecondLevelCompositionExplanationStep] = Field(default_factory=list)


class SecondLevelAutoCompositionFailure(BaseModel):
    status: SecondLevelAutoCompositionStatus = SecondLevelAutoCompositionStatus.FAILED
    stage: SecondLevelAutoCompositionFailureStage
    error_code: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    recoverable: bool = False
    plan: Optional[SecondLevelCompositionPlan] = None
    acquisition_results: List[SkillAcquisitionResult] = Field(default_factory=list)
    definition: Optional[SecondLevelSkillDefinition] = None
    validation: Optional[SecondLevelSkillExecutionResult | SecondLevelSkillFailure] = None
    save_decision: Optional[SecondLevelSaveDecision] = None
    explanation: List[SecondLevelCompositionExplanationStep] = Field(default_factory=list)
