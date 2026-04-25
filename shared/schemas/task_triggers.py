from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class TaskTriggerType(str, Enum):
    ONE_SHOT = "one_shot"
    DAILY = "daily"
    WEEKLY = "weekly"
    CONDITION = "condition"


class TaskTriggerStatus(str, Enum):
    ACTIVE = "active"
    PAUSED = "paused"
    DISABLED = "disabled"
    FAILED = "failed"


class TaskTriggerRunStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    SKIPPED = "skipped"


class TaskTriggerFailureStage(str, Enum):
    CONTRACT_VALIDATION_FAILED = "contract_validation_failed"
    ASSET_VALIDATION_FAILED = "asset_validation_failed"
    TRIGGER_NOT_FOUND = "trigger_not_found"
    TRIGGER_INACTIVE = "trigger_inactive"
    SCHEDULE_VALIDATION_FAILED = "schedule_validation_failed"
    PERSISTENCE_FAILED = "persistence_failed"
    EXECUTION_FAILED = "execution_failed"


class TaskTrigger(BaseModel):
    trigger_id: str
    user_id: str
    asset_id: str
    trigger_type: TaskTriggerType
    schedule: Dict[str, Any] = Field(default_factory=dict)
    condition: Dict[str, Any] = Field(default_factory=dict)
    timezone: str = "UTC"
    input_values: Dict[str, Any] = Field(default_factory=dict)
    status: TaskTriggerStatus = TaskTriggerStatus.ACTIVE
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    last_run_id: Optional[str] = None
    last_result_summary: Dict[str, Any] = Field(default_factory=dict)
    last_artifact_refs: List[str] = Field(default_factory=list)
    last_error: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @field_validator("trigger_id", "user_id", "asset_id")
    @classmethod
    def _required_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("field is required")
        return text

    @field_validator("timezone")
    @classmethod
    def _timezone_default(cls, value: str) -> str:
        return (value or "UTC").strip() or "UTC"


class CreateTaskTriggerRequest(BaseModel):
    user_id: str
    asset_id: str
    trigger_type: TaskTriggerType
    schedule: Dict[str, Any] = Field(default_factory=dict)
    condition: Dict[str, Any] = Field(default_factory=dict)
    timezone: str = "UTC"
    input_values: Dict[str, Any] = Field(default_factory=dict)
    status: TaskTriggerStatus = TaskTriggerStatus.ACTIVE

    @field_validator("user_id", "asset_id")
    @classmethod
    def _required_text(cls, value: str) -> str:
        text = (value or "").strip()
        if not text:
            raise ValueError("field is required")
        return text


class TaskTriggerResult(BaseModel):
    status: str = "success"
    trigger: TaskTrigger


class TaskTriggerListResult(BaseModel):
    status: str = "success"
    items: List[TaskTrigger] = Field(default_factory=list)


class TaskTriggerFireResult(BaseModel):
    trigger_id: str
    status: TaskTriggerRunStatus
    fired_at: datetime = Field(default_factory=utc_now)
    run_id: Optional[str] = None
    result_summary: Dict[str, Any] = Field(default_factory=dict)
    artifact_refs: List[str] = Field(default_factory=list)
    error: Dict[str, Any] = Field(default_factory=dict)
    failed_step: Dict[str, Any] = Field(default_factory=dict)
    provider: str = ""
    source: str = ""
    downstream_statuses: List[Dict[str, Any]] = Field(default_factory=list)
    next_run_at: Optional[datetime] = None


class RunDueTaskTriggersRequest(BaseModel):
    user_id: Optional[str] = None
    now: Optional[datetime] = None
    limit: int = 50

    @field_validator("limit")
    @classmethod
    def _limit_range(cls, value: int) -> int:
        if value < 1:
            return 1
        if value > 200:
            return 200
        return value


class RunDueTaskTriggersResult(BaseModel):
    status: str = "success"
    now: datetime
    attempted: List[TaskTriggerFireResult] = Field(default_factory=list)
    skipped: List[TaskTriggerFireResult] = Field(default_factory=list)


class TaskTriggerFailure(BaseModel):
    status: str = "failed"
    stage: TaskTriggerFailureStage
    error_code: str
    message: str
    details: Dict[str, Any] = Field(default_factory=dict)
    recoverable: bool = False


__all__ = [
    "CreateTaskTriggerRequest",
    "RunDueTaskTriggersRequest",
    "RunDueTaskTriggersResult",
    "TaskTrigger",
    "TaskTriggerFailure",
    "TaskTriggerFailureStage",
    "TaskTriggerFireResult",
    "TaskTriggerListResult",
    "TaskTriggerResult",
    "TaskTriggerRunStatus",
    "TaskTriggerStatus",
    "TaskTriggerType",
    "utc_now",
]
