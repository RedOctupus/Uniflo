from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from shared.schemas.trace_record import WorkflowTrace


class TaskStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class WorkflowTask(BaseModel):
    task_id: str
    request: str
    status: TaskStatus
    created_at: str
    updated_at: str
    workflow_id: str = ""
    result_json: Dict[str, Any] = Field(default_factory=dict)
    error: str = ""


class WorkflowStatusResponse(BaseModel):
    task: WorkflowTask
    traces: List[Dict[str, Any]] = Field(default_factory=list)


class WorkflowState(BaseModel):
    request_context: Dict[str, Any]
    collected_data: List[Any] = Field(default_factory=list)
    normalized_entities: Dict[str, Any] = Field(default_factory=dict)
    final_result: Dict[str, Any] = Field(default_factory=dict)
    trace_refs: List[str] = Field(default_factory=list)


class WorkflowRunResult(BaseModel):
    workflow_id: str
    task_id: str
    state: WorkflowState
    traces: List[WorkflowTrace] = Field(default_factory=list)


__all__ = [
    "TaskStatus",
    "WorkflowTask",
    "WorkflowStatusResponse",
    "WorkflowState",
    "WorkflowRunResult",
]
