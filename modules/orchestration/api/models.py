from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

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


class ChatRequest(BaseModel):
    prompt: str
    session_id: Optional[str] = None
    stream: bool = False
    context: Dict[str, Any] = Field(default_factory=dict)
    options: Dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    content: str
    status: str = "success"
    metadata: Dict[str, Any] = Field(default_factory=dict)
    session_id: Optional[str] = None
    run_id: Optional[str] = None
    requires_followup: bool = False
    error: Optional[str] = None


class AgentStatusResponse(BaseModel):
    status: str
    agent_initialized: bool
    timestamp: str
    error: Optional[str] = None
