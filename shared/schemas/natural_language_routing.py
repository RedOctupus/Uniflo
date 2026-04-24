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


class NaturalLanguageRouteRequest(BaseModel):
    user_input: str
    user_id: str = "default_user"
    candidate_limit: int = 3
    min_candidate_score: float = 0.24
    allow_auto_compose_fallback: bool = True
    auto_compose_validation_inputs: Dict[str, Any] = Field(default_factory=dict)
    source_run_id: Optional[str] = None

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
    input_output_summary: Dict[str, Any] = Field(default_factory=dict)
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


class NaturalLanguageRouteFailure(BaseModel):
    status: NaturalLanguageRouteStatus = NaturalLanguageRouteStatus.FAILED
    stage: NaturalLanguageRouteFailureStage
    error_code: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    recoverable: bool = False
    explanation: List[NaturalLanguageRouteExplanationStep] = Field(default_factory=list)


__all__ = [
    "NaturalLanguageNextAction",
    "NaturalLanguageRouteExplanationStatus",
    "NaturalLanguageRouteExplanationStep",
    "NaturalLanguageRouteFailure",
    "NaturalLanguageRouteFailureStage",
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
