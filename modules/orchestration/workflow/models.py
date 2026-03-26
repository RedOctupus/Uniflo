from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from modules.data_ingest.core.models import DataResult


class WorkflowStepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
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


class WorkflowState(BaseModel):
    request_context: Dict[str, Any]
    collected_data: List[DataResult] = Field(default_factory=list)
    normalized_entities: Dict[str, Any] = Field(default_factory=dict)
    final_result: Dict[str, Any] = Field(default_factory=dict)
    trace_refs: List[str] = Field(default_factory=list)


class WorkflowRunResult(BaseModel):
    workflow_id: str
    task_id: str
    state: WorkflowState
    traces: List[WorkflowTrace] = Field(default_factory=list)
