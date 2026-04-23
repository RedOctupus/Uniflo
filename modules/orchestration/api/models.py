from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from shared.schemas.run import ContractRun, Plan, PlanAction

from shared.schemas.workflow_state import (
    TaskStatus,
    WorkflowStatusResponse,
    WorkflowTask,
)


class WorkflowSubmitRequest(BaseModel):
    request: str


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


class RunCreateRequest(BaseModel):
    task: str
    session_id: Optional[str] = None
    owner_id: str = "default_user"
    source: str = "chat"
    target_type: str = "prompt"


class RunCreateResponse(BaseModel):
    ok: bool = True
    run: ContractRun
    plan: Plan


class PlanActionApiRequest(BaseModel):
    plan_id: str
    version: int
    action: PlanAction
    reason: Optional[str] = None
    requested_by: str = "default_user"


class CheckpointRecoveryApiRequest(BaseModel):
    requested_by: str = "default_user"


class PlanActionEventSummary(BaseModel):
    event_id: str
    run_id: str
    event_type: str
    seq: int
    visibility: str


class PlanActionResponse(BaseModel):
    ok: bool = True
    run: ContractRun
    plan: Plan
    event: PlanActionEventSummary


class RunStatusResponse(BaseModel):
    ok: bool = True
    run: ContractRun


class CurrentPlanResponse(BaseModel):
    ok: bool = True
    plan: Plan


class RunEventsResponse(BaseModel):
    ok: bool = True
    events: List[Dict[str, Any]]


class RunAuditResponse(BaseModel):
    ok: bool = True
    run_id: str
    checkpoints: List[Dict[str, Any]]
    artifact_refs: List[Dict[str, Any]]
    relation_refs: List[Dict[str, Any]]


class AgentStatusResponse(BaseModel):
    status: str
    agent_initialized: bool
    timestamp: str
    error: Optional[str] = None
