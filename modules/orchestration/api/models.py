from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List

from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class WorkflowSubmitRequest(BaseModel):
    request: str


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
