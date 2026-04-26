from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class PolicySource(str, Enum):
    LLM_AGENT = "llm_agent"
    DETERMINISTIC_GUARDRAIL = "deterministic_guardrail"
    FALLBACK = "fallback"
    TEST_FAKE = "test_fake"


class PolicyTask(str, Enum):
    DIALOG_INTENT = "dialog_intent"
    TOOL_ARGUMENTS = "tool_arguments"
    SKILL_INPUTS = "skill_inputs"
    PROVIDER_CONFIG = "provider_config"
    COMMAND_PLACEHOLDERS = "command_placeholders"
    RESOLVER = "resolver"


class PolicyRisk(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class FieldSource(BaseModel):
    field: str
    value_summary: str = ""
    source_type: str = "user_text"
    source_text_excerpt: str = ""
    confidence: float = 0.0

    @field_validator("confidence")
    @classmethod
    def _confidence_range(cls, value: float) -> float:
        return min(1.0, max(0.0, value))


class SchemaError(BaseModel):
    field: str = ""
    error_code: str
    message: str
    expected: str = ""
    received_summary: str = ""
    recoverable: bool = True


class SafetyBlock(BaseModel):
    code: str
    message: str
    recoverable: bool = True
    blocked_mutation: str = ""


class PolicyContext(BaseModel):
    policy_task: PolicyTask
    user_text: str = ""
    original_user_input: str = ""
    pending_state: dict[str, Any] = Field(default_factory=dict)
    allowed_actions: list[str] = Field(default_factory=list)
    known_inputs: dict[str, Any] = Field(default_factory=dict)
    required_inputs: list[str] = Field(default_factory=list)
    skill_context: dict[str, Any] = Field(default_factory=dict)
    tool_context: dict[str, Any] = Field(default_factory=dict)
    resolver_context: dict[str, Any] = Field(default_factory=dict)
    runtime_context: dict[str, Any] = Field(default_factory=dict)
    risk_level: PolicyRisk = PolicyRisk.LOW


class DialogPolicyDecision(BaseModel):
    decision: str
    confidence: float = 0.0
    allowed_action: str = ""
    reason: str = ""
    missing_inputs: list[str] = Field(default_factory=list)
    next_mutation: str = ""
    risk: PolicyRisk = PolicyRisk.LOW
    source: PolicySource = PolicySource.DETERMINISTIC_GUARDRAIL
    model_provider: str = ""
    safety_blocks: list[SafetyBlock] = Field(default_factory=list)
    fallback_reason: str = ""

    @field_validator("confidence")
    @classmethod
    def _confidence_range(cls, value: float) -> float:
        return min(1.0, max(0.0, value))


class ToolArgumentPolicyDecision(BaseModel):
    normalized_inputs: dict[str, Any] = Field(default_factory=dict)
    provider_config: dict[str, Any] = Field(default_factory=dict)
    resolver_evidence: list[dict[str, Any]] = Field(default_factory=list)
    field_sources: list[FieldSource] = Field(default_factory=list)
    missing_inputs: list[str] = Field(default_factory=list)
    schema_errors: list[SchemaError] = Field(default_factory=list)
    confidence: float = 0.0
    reason: str = ""
    fallback_reason: str = ""
    safety_blocks: list[SafetyBlock] = Field(default_factory=list)
    source: PolicySource = PolicySource.DETERMINISTIC_GUARDRAIL
    model_provider: str = ""

    @field_validator("confidence")
    @classmethod
    def _confidence_range(cls, value: float) -> float:
        return min(1.0, max(0.0, value))


class PolicyEvidence(BaseModel):
    policy_source: str = ""
    model_provider: str = ""
    confidence: float = 0.0
    normalized_inputs: dict[str, Any] = Field(default_factory=dict)
    provider_config: dict[str, Any] = Field(default_factory=dict)
    resolver_evidence: list[dict[str, Any]] = Field(default_factory=list)
    field_sources: list[dict[str, Any]] = Field(default_factory=list)
    schema_errors: list[dict[str, Any]] = Field(default_factory=list)
    fallback_reason: str = ""
    safety_blocks: list[dict[str, Any]] = Field(default_factory=list)
    allowed_action: str = ""
    next_mutation: str = ""
    risk: str = ""

    @field_validator("confidence")
    @classmethod
    def _confidence_range(cls, value: float) -> float:
        return min(1.0, max(0.0, value))
