from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator

from shared.schemas.second_level_auto_composition import (
    SecondLevelAutoCompositionFailure,
    SecondLevelAutoCompositionResult,
)
from shared.schemas.second_level_skill import SecondLevelSkillDefinition


class NaturalLanguageRouteType(str, Enum):
    CHAT_ONLY = "chat_only"
    FIRST_LEVEL_ROUTE = "first_level_route"
    SECOND_LEVEL_ROUTE = "second_level_route"
    CLARIFICATION_REQUIRED = "clarification_required"


class NaturalLanguageRouteStatus(str, Enum):
    ROUTED = "routed"
    CONFIRMATION_REQUIRED = "confirmation_required"
    CLARIFICATION_REQUIRED = "clarification_required"
    FAILED = "failed"


class NaturalLanguageNextAction(str, Enum):
    CHAT_ONLY = "chat_only"
    FIRST_LEVEL_CANDIDATE = "first_level_candidate"
    CONFIRM_SECOND_LEVEL_CANDIDATE = "confirm_second_level_candidate"
    COMPLETE_INPUTS = "complete_inputs"
    CONFIRM_PARAMETERS = "confirm_parameters"
    CONFIRM_REMOTE_OR_DEPENDENCY = "confirm_remote_or_dependency"
    EXECUTE_SECOND_LEVEL = "execute_second_level"
    CLARIFY = "clarify"
    FAILED = "failed"


class SecondLevelCandidateSource(str, Enum):
    PERSONAL_SPACE_ASSET = "personal_space_asset"
    LOCAL_SECOND_LEVEL_DEFINITION = "local_second_level_definition"
    AUTO_COMPOSED = "auto_composed"


class RouteConfirmationStatus(str, Enum):
    PENDING_CONFIRMATION = "pending_confirmation"


class NaturalLanguageRouteStage(str, Enum):
    CONTRACT_VALIDATION = "contract_validation"
    CLASSIFICATION = "classification"
    PERSONAL_SPACE_SEARCH = "personal_space_search"
    LOCAL_DEFINITION_SEARCH = "local_definition_search"
    AUTO_COMPOSE_FALLBACK = "auto_compose_fallback"
    ADAPTER = "adapter"


class NaturalLanguageRouteFailureStage(str, Enum):
    CONTRACT_VALIDATION_FAILED = "contract_validation_failed"
    CLASSIFICATION_FAILED = "classification_failed"
    PERSONAL_SPACE_SEARCH_FAILED = "personal_space_search_failed"
    LOCAL_DEFINITION_SEARCH_FAILED = "local_definition_search_failed"
    AUTO_COMPOSE_FALLBACK_FAILED = "auto_compose_fallback_failed"
    ADAPTER_FAILED = "adapter_failed"


class NaturalLanguageRouteExplanationStatus(str, Enum):
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"


class NaturalLanguageClassifierSource(str, Enum):
    LLM = "llm"
    DETERMINISTIC = "deterministic"
    FALLBACK = "fallback"


class DialogIntentType(str, Enum):
    CONFIRM_CANDIDATE = "confirm_candidate"
    CONFIRM_EXECUTION = "confirm_execution"
    REJECT_OR_CANCEL = "reject_or_cancel"
    SAVE = "save"
    END_WITHOUT_SAVE = "end_without_save"
    ADJUSTMENT_REQUEST = "adjustment_request"
    ASK_QUESTION_OR_AMBIGUOUS = "ask_question_or_ambiguous"
    PROVIDE_MISSING_INPUT = "provide_missing_input"


class NaturalLanguagePendingStateType(str, Enum):
    CANDIDATE_CONFIRMATION = "candidate_confirmation"
    INPUT_COMPLETION = "input_completion"
    PARAMETER_CONFIRMATION = "parameter_confirmation"
    REMOTE_CONFIRMATION = "remote_confirmation"
    DEPENDENCY_CONFIRMATION = "dependency_confirmation"
    CLARIFICATION = "clarification"
    POST_EXECUTION_REVIEW = "post_execution_review"
    ADJUSTMENT_REQUEST = "adjustment_request"
    TRIGGER_CLARIFICATION = "trigger_clarification"
    TRIGGER_CONFIRMATION = "trigger_confirmation"
    AUTO_COMPOSE_REMOTE_CONFIRMATION = "auto_compose_remote_confirmation"
    AUTO_COMPOSE_DEPENDENCY_CONFIRMATION = "auto_compose_dependency_confirmation"
    AUTO_COMPOSE_CAPABILITY_CHOICE = "auto_compose_capability_choice"
    EXECUTION_RECOVERY_CHOICE = "execution_recovery_choice"


class CapabilitySummary(BaseModel):
    source: str
    identifier: str
    name: str = ""
    description: str = ""
    user_goal: str = ""
    intent: str = ""
    tags: List[str] = Field(default_factory=list)
    required_inputs: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class NaturalLanguageCapabilityContext(BaseModel):
    first_level_skills: List[CapabilitySummary] = Field(default_factory=list)
    second_level_definitions: List[CapabilitySummary] = Field(default_factory=list)
    personal_space_assets: List[CapabilitySummary] = Field(default_factory=list)
    pending_state_summary: Dict[str, Any] = Field(default_factory=dict)


class NaturalLanguageClassificationDecision(BaseModel):
    route_type: NaturalLanguageRouteType
    confidence: float = 0.0
    reason: str = ""
    candidate_need_summary: str = ""
    suggested_required_inputs: List[str] = Field(default_factory=list)
    required_capability_areas: List[str] = Field(default_factory=list)
    first_level_coverage: Dict[str, Any] = Field(default_factory=dict)
    whether_existing_second_level_may_match: bool = False
    whether_first_level_is_enough: bool = False
    classifier_source: NaturalLanguageClassifierSource = NaturalLanguageClassifierSource.DETERMINISTIC
    fallback_reason: str = ""

    @field_validator("confidence")
    @classmethod
    def _confidence_range(cls, value: float) -> float:
        if value < 0:
            return 0.0
        if value > 1:
            return 1.0
        return value


class NaturalLanguagePendingState(BaseModel):
    state_type: NaturalLanguagePendingStateType
    original_user_input: str = ""
    route_result: Dict[str, Any] = Field(default_factory=dict)
    candidate: Dict[str, Any] = Field(default_factory=dict)
    collected_inputs: Dict[str, Any] = Field(default_factory=dict)
    missing_inputs: List[str] = Field(default_factory=list)
    acquisition_request: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class NaturalLanguageParameterExtractionResult(BaseModel):
    values: Dict[str, Any] = Field(default_factory=dict)
    missing_inputs: List[str] = Field(default_factory=list)
    confidence: float = 0.0
    reason: str = ""
    source: str = "rule"

    @field_validator("confidence")
    @classmethod
    def _param_confidence_range(cls, value: float) -> float:
        if value < 0:
            return 0.0
        if value > 1:
            return 1.0
        return value


class DialogIntentDecision(BaseModel):
    intent: DialogIntentType
    confidence: float = 0.0
    reason: str = ""
    source: NaturalLanguageClassifierSource = NaturalLanguageClassifierSource.DETERMINISTIC
    fallback_reason: str = ""
    safe_to_advance: bool = False
    policy_evidence: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("confidence")
    @classmethod
    def _intent_confidence_range(cls, value: float) -> float:
        if value < 0:
            return 0.0
        if value > 1:
            return 1.0
        return value


class ParameterExtractionDecision(BaseModel):
    values: Dict[str, Any] = Field(default_factory=dict)
    missing_inputs: List[str] = Field(default_factory=list)
    confidence: float = 0.0
    reason: str = ""
    source: NaturalLanguageClassifierSource = NaturalLanguageClassifierSource.DETERMINISTIC
    fallback_reason: str = ""
    ignored_reply_as_dialog_intent: bool = False
    policy_evidence: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("confidence")
    @classmethod
    def _extraction_confidence_range(cls, value: float) -> float:
        if value < 0:
            return 0.0
        if value > 1:
            return 1.0
        return value


class RenderedExecutionResult(BaseModel):
    user_facing_answer: str
    data_source_summary: str = ""
    limitations: List[str] = Field(default_factory=list)
    artifact_refs: List[str] = Field(default_factory=list)
    renderer_source: NaturalLanguageClassifierSource = NaturalLanguageClassifierSource.DETERMINISTIC
    fallback_reason: str = ""


class CandidatePresentationSummary(BaseModel):
    name: str = ""
    match_reason: str = ""
    source: str = ""
    provider: str = "unknown"
    required_inputs: List[str] = Field(default_factory=list)
    expected_output: str = ""
    risks: List[str] = Field(default_factory=list)
    is_mock_or_demo: bool = False
    required_capability_areas: List[str] = Field(default_factory=list)
    covered_capability_areas: List[str] = Field(default_factory=list)
    missing_capability_areas: List[str] = Field(default_factory=list)
    coverage_sufficient: bool = True
    constraint_match: Dict[str, Any] = Field(default_factory=dict)


class CapabilityCoverage(BaseModel):
    required_capability_areas: List[str] = Field(default_factory=list)
    covered_capability_areas: List[str] = Field(default_factory=list)
    missing_capability_areas: List[str] = Field(default_factory=list)
    coverage_sufficient: bool = True
    coverage_reason: str = ""
    constraint_match: Dict[str, Any] = Field(default_factory=dict)


class ConstraintMatchDecision(BaseModel):
    is_match: bool = True
    confidence: float = 0.0
    matched_constraints: List[str] = Field(default_factory=list)
    mismatched_constraints: List[str] = Field(default_factory=list)
    missing_constraints: List[str] = Field(default_factory=list)
    reason: str = ""
    source: NaturalLanguageClassifierSource = NaturalLanguageClassifierSource.DETERMINISTIC
    fallback_reason: str = ""

    @field_validator("confidence")
    @classmethod
    def _constraint_confidence_range(cls, value: float) -> float:
        if value < 0:
            return 0.0
        if value > 1:
            return 1.0
        return value


class NaturalLanguageContinuationResult(BaseModel):
    content: str
    status: str = "success"
    metadata: Dict[str, Any] = Field(default_factory=dict)
    pending_state: Optional[NaturalLanguagePendingState] = None


class NaturalLanguageRouteRequest(BaseModel):
    user_input: str
    user_id: str = "default_user"
    candidate_limit: int = 3
    min_candidate_score: float = 0.24
    allow_auto_compose_fallback: bool = True
    auto_compose_validation_inputs: Dict[str, Any] = Field(default_factory=dict)
    source_run_id: Optional[str] = None
    pending_state_summary: Dict[str, Any] = Field(default_factory=dict)

    @field_validator("user_input", "user_id")
    @classmethod
    def _required_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("field is required")
        return text

    @field_validator("candidate_limit")
    @classmethod
    def _candidate_limit(cls, value: int) -> int:
        if value < 1:
            return 1
        if value > 10:
            return 10
        return value

    @field_validator("min_candidate_score")
    @classmethod
    def _score_range(cls, value: float) -> float:
        if value < 0:
            return 0.0
        if value > 1:
            return 1.0
        return value


class NaturalLanguageRouteExplanationStep(BaseModel):
    stage: NaturalLanguageRouteStage
    status: NaturalLanguageRouteExplanationStatus
    reason: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RouteConfirmationGate(BaseModel):
    status: RouteConfirmationStatus = RouteConfirmationStatus.PENDING_CONFIRMATION
    reason: str = "User confirmation is required before using or executing this second-level skill."
    required_inputs: List[str] = Field(default_factory=list)
    next_phase: str = "P2-6B"


class SecondLevelRouteCandidate(BaseModel):
    candidate_id: str
    source: SecondLevelCandidateSource
    score: float = 0.0
    match_reasons: List[str] = Field(default_factory=list)
    why_suitable: str = ""
    required_inputs: List[str] = Field(default_factory=list)
    capability_summary: Dict[str, Any] = Field(default_factory=dict)
    capability_coverage: CapabilityCoverage = Field(default_factory=CapabilityCoverage)
    input_output_summary: Dict[str, Any] = Field(default_factory=dict)
    presentation: CandidatePresentationSummary | None = None
    second_level_skill_id: str = ""
    asset_id: str = ""
    definition: Optional[SecondLevelSkillDefinition] = None
    auto_composition: Optional[
        SecondLevelAutoCompositionResult | SecondLevelAutoCompositionFailure
    ] = None
    confirmation: RouteConfirmationGate = Field(default_factory=RouteConfirmationGate)


class NaturalLanguageRouteResult(BaseModel):
    status: NaturalLanguageRouteStatus
    route_type: NaturalLanguageRouteType
    next_action: NaturalLanguageNextAction
    classification_reason: str = ""
    first_level_query: str = ""
    candidates: List[SecondLevelRouteCandidate] = Field(default_factory=list)
    clarification_questions: List[str] = Field(default_factory=list)
    fallback_result: Optional[
        SecondLevelAutoCompositionResult | SecondLevelAutoCompositionFailure
    ] = None
    explanation: List[NaturalLanguageRouteExplanationStep] = Field(default_factory=list)
    classification: Optional[NaturalLanguageClassificationDecision] = None
    capability_context: Optional[NaturalLanguageCapabilityContext] = None


class NaturalLanguageRouteFailure(BaseModel):
    status: NaturalLanguageRouteStatus = NaturalLanguageRouteStatus.FAILED
    stage: NaturalLanguageRouteFailureStage
    error_code: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    recoverable: bool = False
    explanation: List[NaturalLanguageRouteExplanationStep] = Field(default_factory=list)


__all__ = [
    "CapabilityCoverage",
    "CandidatePresentationSummary",
    "ConstraintMatchDecision",
    "DialogIntentDecision",
    "DialogIntentType",
    "NaturalLanguageNextAction",
    "NaturalLanguageRouteExplanationStatus",
    "NaturalLanguageRouteExplanationStep",
    "NaturalLanguageRouteFailure",
    "NaturalLanguageRouteFailureStage",
    "NaturalLanguageCapabilityContext",
    "NaturalLanguageClassificationDecision",
    "NaturalLanguageClassifierSource",
    "NaturalLanguageContinuationResult",
    "NaturalLanguageParameterExtractionResult",
    "NaturalLanguagePendingState",
    "NaturalLanguagePendingStateType",
    "ParameterExtractionDecision",
    "RenderedExecutionResult",
    "NaturalLanguageRouteRequest",
    "NaturalLanguageRouteResult",
    "NaturalLanguageRouteStage",
    "NaturalLanguageRouteStatus",
    "NaturalLanguageRouteType",
    "RouteConfirmationGate",
    "RouteConfirmationStatus",
    "SecondLevelCandidateSource",
    "SecondLevelRouteCandidate",
]
