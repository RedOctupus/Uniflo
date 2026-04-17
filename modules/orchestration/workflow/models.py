from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field

from modules.data_ingest.core.models import DataResult
from shared.schemas.trace_record import WorkflowStepStatus, WorkflowTrace
from shared.schemas.workflow_state import WorkflowRunResult as SharedWorkflowRunResult


class WorkflowState(BaseModel):
    request_context: Dict[str, Any]
    collected_data: List[DataResult] = Field(default_factory=list)
    normalized_entities: Dict[str, Any] = Field(default_factory=dict)
    final_result: Dict[str, Any] = Field(default_factory=dict)
    trace_refs: List[str] = Field(default_factory=list)


class WorkflowRunResult(SharedWorkflowRunResult):
    state: WorkflowState


__all__ = [
    "WorkflowStepStatus",
    "WorkflowTrace",
    "WorkflowState",
    "WorkflowRunResult",
]
