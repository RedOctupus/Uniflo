from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from shared.schemas.skill_creation import SkillCreationRequest
from shared.schemas.skill_manifest import SkillManifest
from shared.schemas.skill_source import SkillSourceType


class SkillAcquisitionStage(str, Enum):
    LOCAL_HIT = "local_hit"
    LOCAL_MISS = "local_miss"
    LOCAL_DISABLED = "local_disabled"
    REMOTE_HIT = "remote_hit"
    REMOTE_CONFIRMATION_REQUIRED = "remote_confirmation_required"
    REMOTE_INSTALL = "remote_install"
    REMOTE_INSTALL_REJECTED = "remote_install_rejected"
    DEPENDENCY_CONFIRMATION_REQUIRED = "dependency_confirmation_required"
    DEPENDENCY_INSTALL = "dependency_install"
    DEPENDENCY_INSTALL_REJECTED = "dependency_install_rejected"
    EXECUTION_VERIFICATION = "execution_verification"
    EXECUTION_VERIFICATION_FAILED = "execution_verification_failed"
    REMOTE_MISS = "remote_miss"
    REMOTE_DISABLED = "remote_disabled"
    LOCAL_CREATE_FALLBACK = "local_create_fallback"
    CREATE_DISABLED = "create_disabled"
    FAILURE = "failure"


class SkillAcquisitionStatus(str, Enum):
    LOCAL_HIT = "local_hit"
    REMOTE_CONFIRMATION_REQUIRED = "remote_confirmation_required"
    DEPENDENCY_CONFIRMATION_REQUIRED = "dependency_confirmation_required"
    REMOTE_INSTALL = "remote_install"
    LOCAL_CREATE_FALLBACK = "local_create_fallback"
    FAILED = "failed"


class SkillAcquisitionRemoteConfirmation(str, Enum):
    NONE = "none"
    CONFIRM = "confirm"
    REJECT = "reject"


class SkillAcquisitionDependencyConfirmation(str, Enum):
    NONE = "none"
    CONFIRM = "confirm"
    REJECT = "reject"


class SkillAcquisitionExplanationStep(BaseModel):
    stage: SkillAcquisitionStage
    reason: str
    source_type: Optional[SkillSourceType] = None
    source_ref: str = ""
    candidate_count: int = 0
    candidates: List[Dict[str, Any]] = Field(default_factory=list)
    blocked_reason: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)


class SkillAcquisitionNeed(BaseModel):
    original_query: str
    normalized_query: str
    search_terms: List[str] = Field(default_factory=list)
    platform: Optional[str] = None
    category: Optional[str] = None
    constraints: Dict[str, Any] = Field(default_factory=dict)
    interpreter: str = "rule_fallback"
    confidence: float = 0.0


class PendingRemoteCandidate(BaseModel):
    source_type: SkillSourceType
    source_ref: str
    name: str
    description: str = ""
    platform: Optional[str] = None
    category: Optional[str] = None
    install_reason: str = ""
    risk_summary: str = ""
    boundary: str = ""


class PendingDependencyPlan(BaseModel):
    plan_id: str
    skill_id: str
    dependencies: List[str] = Field(default_factory=list)
    install_commands: List[str] = Field(default_factory=list)
    risk_summary: str = ""
    boundary: str = ""


class SkillUsabilityVerification(BaseModel):
    dependency_ready: bool = False
    missing_dependencies: List[str] = Field(default_factory=list)
    dependency_install_attempted: bool = False
    execution_verified: bool = False
    execution_status: str = ""
    selected_command: str = ""
    report_path: str = ""
    summary: str = ""
    blocked_reason: str = ""
    error_code: str = ""
    output_summary: str = ""
    identity_match: bool = False
    identity_evidence: Dict[str, Any] = Field(default_factory=dict)
    semantic_verification_status: str = ""
    provider: str = ""
    source_type: str = ""
    is_mock_or_demo: bool = False


class SkillAcquisitionRequest(BaseModel):
    query: str
    platform: Optional[str] = None
    category: Optional[str] = None
    limit: int = 5
    allow_local_search: bool = True
    allow_remote_search: bool = True
    remote_sources: List[SkillSourceType] = Field(
        default_factory=lambda: [SkillSourceType.SKILLSMP, SkillSourceType.SKILLHUB]
    )
    remote_source_ref: str = ""
    remote_confirmation: SkillAcquisitionRemoteConfirmation = (
        SkillAcquisitionRemoteConfirmation.NONE
    )
    confirmed_source_type: Optional[SkillSourceType] = None
    confirmed_source_ref: str = ""
    dependency_confirmation: SkillAcquisitionDependencyConfirmation = (
        SkillAcquisitionDependencyConfirmation.NONE
    )
    confirmed_dependency_plan_id: str = ""
    confirmed_skill_id: str = ""
    allow_dependency_install: bool = True
    verification_inputs: Dict[str, Any] = Field(default_factory=dict)
    allow_create_fallback: bool = True
    allow_mock_fallback: bool = False
    creation_request: Optional[SkillCreationRequest] = None

    @field_validator("query")
    @classmethod
    def _query_not_empty(cls, value: str) -> str:
        query = (value or "").strip()
        if not query:
            raise ValueError("query is required")
        return query

    @field_validator("limit")
    @classmethod
    def _bound_limit(cls, value: int) -> int:
        if value < 1:
            return 1
        if value > 20:
            return 20
        return value

    @model_validator(mode="after")
    def _validate_source_refs(self) -> "SkillAcquisitionRequest":
        if SkillSourceType.GITHUB in self.remote_sources and not self.remote_source_ref:
            raise ValueError("github remote source requires remote_source_ref")
        if self.remote_confirmation != SkillAcquisitionRemoteConfirmation.NONE:
            if not self.confirmed_source_type or not self.confirmed_source_ref:
                raise ValueError(
                    "remote confirmation requires confirmed_source_type and confirmed_source_ref"
                )
        if self.dependency_confirmation != SkillAcquisitionDependencyConfirmation.NONE:
            if not self.confirmed_dependency_plan_id or not self.confirmed_skill_id:
                raise ValueError(
                    "dependency confirmation requires confirmed_dependency_plan_id and confirmed_skill_id"
                )
        return self


class SkillAcquisitionResult(BaseModel):
    status: SkillAcquisitionStatus
    skill_id: str = ""
    manifest: Optional[SkillManifest] = None
    installed_path: str = ""
    source_type: Optional[SkillSourceType] = None
    source_ref: str = ""
    pending_remote_candidate: Optional[PendingRemoteCandidate] = None
    pending_dependency_plan: Optional[PendingDependencyPlan] = None
    usability_verification: Optional[SkillUsabilityVerification] = None
    remote_install_evidence: Dict[str, Any] = Field(default_factory=dict)
    error_code: str = ""
    recoverable: bool = True
    explanation: List[SkillAcquisitionExplanationStep] = Field(default_factory=list)
    failure: str = ""
