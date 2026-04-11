from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel


class WorkflowStepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING_INPUT = "waiting_input"
    RETRYING = "retrying"
    DEGRADED = "degraded"
    COMPLETED = "completed"
    FAILED = "failed"

class WorkflowTrace(BaseModel):
    task_id: str
    workflow_id: str
    step_id: str
    tool_or_skill_id: str
    input_summary: str = ""
    output_summary: str = ""
    status: WorkflowStepStatus
    started_at: str
    finished_at: Optional[str] = None
    artifact_path: str = ""
    
    # Phase B Trace Governance fields
    decision_reason: Optional[str] = None
    route_selected: Optional[str] = None
    fallback_used: bool = False
    error_code: Optional[str] = None
    degraded: bool = False


TraceRecord = WorkflowTrace

__all__ = ["TraceRecord", "WorkflowStepStatus", "WorkflowTrace"]
