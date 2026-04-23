from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from modules.data_ingest.skill_registry.models import SkillCapabilityManifest, SkillManifest
from shared.schemas.skill_source import EligibilityCheckSchema


class SkillCreationMode(str, Enum):
    CONTROLLED_TEMPLATE = "controlled_template"


class SkillCreationStage(str, Enum):
    CONTRACT_VALIDATION_FAILED = "contract_validation_failed"
    TEMPLATE_GENERATION_FAILED = "template_generation_failed"
    REGISTRATION_FAILED = "registration_failed"
    ELIGIBILITY_FAILED = "eligibility_failed"
    EXECUTION_VERIFICATION_FAILED = "execution_verification_failed"


class SkillRegistrationSummary(BaseModel):
    registered: bool = True
    source_type: str
    source_ref: str
    installed_by: str


class SkillExecutionVerificationSummary(BaseModel):
    verified: bool
    status: str
    report_path: str = ""
    summary: str = ""
    run_id: str = ""
    output_preview: Optional[str] = None
    data_result_total: Optional[int] = None


class SkillCreationRequest(BaseModel):
    creation_mode: SkillCreationMode = SkillCreationMode.CONTROLLED_TEMPLATE
    platform: str
    category: str
    name: str
    description: str
    adapter_name: str = "mock"
    capabilities: Optional[SkillCapabilityManifest] = None
    verification_inputs: Dict[str, Any] = Field(default_factory=dict)
    target_root: Optional[str] = None


class SkillCreationResult(BaseModel):
    status: str = "created"
    manifest: SkillManifest
    skill_path: str
    registration: SkillRegistrationSummary
    eligibility_check: EligibilityCheckSchema
    execution_verification: SkillExecutionVerificationSummary
    created_files: List[str] = Field(default_factory=list)


class SkillCreationFailure(BaseModel):
    error_code: str
    message: str
    stage: SkillCreationStage
    details: Dict[str, Any] = Field(default_factory=dict)
    recoverable: bool = False
