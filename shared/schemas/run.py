from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RunState(str, Enum):
    queued = "queued"
    planning = "planning"
    running = "running"
    waiting_input = "waiting_input"
    paused = "paused"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class RunStage(str, Enum):
    intent_parse = "intent_parse"
    plan_build = "plan_build"
    skill_resolve = "skill_resolve"
    subagent_execute = "subagent_execute"
    result_compose = "result_compose"
    persist_asset = "persist_asset"
    done = "done"


class SharedContext(BaseModel):
    goal: Optional[str] = None
    constraints: List[str] = Field(default_factory=list)
    plan_summary: Optional[str] = None
    confirmed_facts: Dict[str, Any] = Field(default_factory=dict)
    artifact_refs: List[str] = Field(default_factory=list)
    environment_summary: Optional[str] = None
    used_skills: List[str] = Field(default_factory=list)
    used_tools: List[str] = Field(default_factory=list)
    used_mcps: List[str] = Field(default_factory=list)
    data_ingest_sources: List[str] = Field(default_factory=list)


class Run(BaseModel):
    run_id: str
    entry_type: str
    second_level_skill_id: Optional[str] = None
    user_id: Optional[str] = None
    source_job_id: Optional[str] = None
    goal: Optional[str] = None
    status: RunState = RunState.queued
    stage: RunStage = RunStage.intent_parse
    shared_context: SharedContext = Field(default_factory=SharedContext)
    result_summary: Optional[Dict[str, Any]] = None
    artifact_refs: List[str] = Field(default_factory=list)
    started_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class P1RunState(str, Enum):
    created = "created"
    planning = "planning"
    awaiting_confirmation = "awaiting_confirmation"
    running = "running"
    paused = "paused"
    failed = "failed"
    completed = "completed"
    cancelled = "cancelled"


class P1RunStage(str, Enum):
    intake = "intake"
    plan = "plan"
    confirm = "confirm"
    execute = "execute"
    checkpoint = "checkpoint"
    audit = "audit"
    complete = "complete"


class PlanStatus(str, Enum):
    draft = "draft"
    awaiting_confirmation = "awaiting_confirmation"
    approved = "approved"
    rejected = "rejected"
    replanning = "replanning"
    superseded = "superseded"


class PlanStepStatus(str, Enum):
    pending = "pending"
    ready = "ready"
    running = "running"
    blocked = "blocked"
    completed = "completed"
    failed = "failed"
    skipped = "skipped"


class PlanAction(str, Enum):
    approve = "approve"
    reject = "reject"
    replan = "replan"
    edit = "edit"


class PlannerMode(str, Enum):
    llm = "llm"
    rule_fallback = "rule_fallback"


class PlannerFallbackReason(str, Enum):
    missing_config = "missing_config"
    missing_api_key = "missing_api_key"
    model_error = "model_error"
    timeout = "timeout"
    invalid_json = "invalid_json"
    invalid_plan = "invalid_plan"


class RunEventVisibility(str, Enum):
    internal = "internal"
    user = "user"
    audit = "audit"


class RunEventType(str, Enum):
    run_created = "run.created"
    run_state_changed = "run.state_changed"
    run_stage_changed = "run.stage_changed"
    message_received = "message.received"
    message_delta = "message.delta"
    plan_created = "plan.created"
    plan_action_requested = "plan.action_requested"
    plan_approved = "plan.approved"
    plan_rejected = "plan.rejected"
    plan_replanned = "plan.replanned"
    skill_selection_succeeded = "skill.selection_succeeded"
    skill_selection_failed = "skill.selection_failed"
    run_skill_bound = "run.skill_bound"
    run_skill_binding_cleared = "run.skill_binding_cleared"
    execution_started = "execution.started"
    execution_step_started = "execution.step_started"
    execution_step_completed = "execution.step_completed"
    execution_step_failed = "execution.step_failed"
    checkpoint_created = "checkpoint.created"
    checkpoint_recovery_requested = "checkpoint.recovery_requested"
    checkpoint_recovered = "checkpoint.recovered"
    checkpoint_recovery_failed = "checkpoint.recovery_failed"
    artifact_created = "artifact.created"
    audit_relation_recorded = "audit.relation_recorded"
    run_failed = "run.failed"
    run_completed = "run.completed"


class ExecutionBridgeFailureCategory(str, Enum):
    bridge_unavailable = "bridge_unavailable"
    unsupported_plan = "unsupported_plan"
    runtime_failure = "runtime_failure"


class SkillSelectionFailureCategory(str, Enum):
    no_skill_match = "no_skill_match"
    ambiguous_skill_match = "ambiguous_skill_match"
    unsupported_for_execution = "unsupported_for_execution"


class ReferenceStatus(str, Enum):
    available = "available"
    unavailable = "unavailable"
    deleted = "deleted"
    deferred = "deferred"


class Shareability(str, Enum):
    private = "private"
    workspace = "workspace"
    shareable_summary = "shareable_summary"


class ArtifactType(str, Enum):
    plan = "plan"
    result = "result"
    log = "log"
    skill_candidate = "skill_candidate"
    dependency_snapshot = "dependency_snapshot"


class AuditRelationType(str, Enum):
    created_by = "created_by"
    uses_skill = "uses_skill"
    uses_tool = "uses_tool"
    produced_artifact = "produced_artifact"
    has_checkpoint = "has_checkpoint"
    has_plan = "has_plan"
    has_subtask = "has_subtask"
    belongs_to_session = "belongs_to_session"


class CheckpointKind(str, Enum):
    manual = "manual"
    stage_boundary = "stage_boundary"
    approval_boundary = "approval_boundary"
    execution_boundary = "execution_boundary"
    completion_boundary = "completion_boundary"
    failure_boundary = "failure_boundary"
    system = "system"


class CheckpointStatus(str, Enum):
    available = "available"
    superseded = "superseded"
    invalidated = "invalidated"
    deleted = "deleted"


class CheckpointRecoveryAction(str, Enum):
    none = "none"
    re_enter_execution_bridge = "re_enter_execution_bridge"
    retry_execution_from_approved_boundary = "retry_execution_from_approved_boundary"


class RunCheckpoint(BaseModel):
    checkpoint_id: str
    run_id: str
    plan_id: Optional[str] = None
    plan_version: Optional[int] = None
    checkpoint_kind: CheckpointKind = CheckpointKind.stage_boundary
    stage: RunStage
    state: Optional[RunState] = None
    status: CheckpointStatus = CheckpointStatus.available
    summary: Optional[str] = None
    recovery_action: CheckpointRecoveryAction = CheckpointRecoveryAction.none
    recovery_eligible: bool = False
    recovery_reason: Optional[str] = None
    shared_context_snapshot: SharedContext
    artifact_ref_ids: List[str] = Field(default_factory=list)
    relation_ref_ids: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utc_now)
    superseded_at: Optional[datetime] = None


class EnvironmentStatus(str, Enum):
    bound = "bound"
    ready = "ready"
    unavailable = "unavailable"
    deleted = "deleted"


class RunEnvironment(BaseModel):
    environment_id: str
    run_id: str
    workspace_ref: Optional[str] = None
    sandbox_ref: Optional[str] = None
    permission_scope: str
    toolset_ref: Optional[str] = None
    mcp_refs: List[str] = Field(default_factory=list)
    status: EnvironmentStatus = EnvironmentStatus.unavailable
    created_at: datetime = Field(default_factory=utc_now)


class ArtifactRef(BaseModel):
    artifact_id: str
    run_id: str
    artifact_type: ArtifactType
    title: Optional[str] = None
    content_ref: str
    shareability: Shareability = Shareability.private
    status: ReferenceStatus = ReferenceStatus.available
    created_at: datetime = Field(default_factory=utc_now)


class AuditRelationRef(BaseModel):
    relation_id: str
    run_id: str
    from_type: str
    from_id: str
    to_type: str
    to_id: str
    relation_type: AuditRelationType
    visibility: RunEventVisibility = RunEventVisibility.audit
    created_at: datetime = Field(default_factory=utc_now)


class PlanStep(BaseModel):
    step_id: str
    title: str
    description: Optional[str] = None
    depends_on: List[str] = Field(default_factory=list)
    status: PlanStepStatus = PlanStepStatus.pending
    assigned_role: Optional[str] = None
    expected_output: Optional[str] = None


class Plan(BaseModel):
    plan_id: str
    run_id: str
    version: int = 1
    status: PlanStatus = PlanStatus.draft
    summary: str
    steps: List[PlanStep]
    risks: List[str] = Field(default_factory=list)
    confirmation_required: bool = True
    planner_mode: Optional[PlannerMode] = None
    planner_fallback_reason: Optional[PlannerFallbackReason] = None
    supersedes_plan_id: Optional[str] = None
    superseded_by_plan_id: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class PlanActionRequest(BaseModel):
    run_id: str
    plan_id: str
    version: int
    action: PlanAction
    reason: Optional[str] = None
    requested_by: str = "default_user"
    requested_at: datetime = Field(default_factory=utc_now)


class RunEvent(BaseModel):
    event_id: str
    run_id: str
    session_id: Optional[str] = None
    event_type: str
    stage: Optional[str] = None
    state: Optional[str] = None
    seq: int
    timestamp: datetime = Field(default_factory=utc_now)
    payload: Dict[str, Any] = Field(default_factory=dict)
    visibility: RunEventVisibility = RunEventVisibility.audit


class ExecutionEventPayload(BaseModel):
    plan_id: Optional[str] = None
    plan_version: Optional[int] = None
    step_id: Optional[str] = None
    plan_step_id: Optional[str] = None
    step_title: Optional[str] = None
    failure_category: Optional[ExecutionBridgeFailureCategory] = None
    reason_summary: Optional[str] = None
    artifact_ids: List[str] = Field(default_factory=list)
    result_summary: Optional[Dict[str, Any]] = None


class CheckpointEventPayload(BaseModel):
    checkpoint_id: str
    plan_id: Optional[str] = None
    plan_version: Optional[int] = None
    checkpoint_kind: Optional[CheckpointKind] = None
    status: Optional[CheckpointStatus] = None
    recovery_action: Optional[CheckpointRecoveryAction] = None
    recovery_eligible: Optional[bool] = None
    reason_summary: Optional[str] = None


class CheckpointRecoveryRequest(BaseModel):
    run_id: str
    checkpoint_id: str
    requested_by: str = "default_user"
    requested_at: datetime = Field(default_factory=utc_now)


class SkillSelectionCandidateSummary(BaseModel):
    skill_id: str
    score: Optional[float] = None
    executable: Optional[bool] = None
    reason_summary: Optional[str] = None


class SkillSelectionEventPayload(BaseModel):
    plan_id: Optional[str] = None
    plan_version: Optional[int] = None
    selected_skill_id: Optional[str] = None
    failure_category: Optional[SkillSelectionFailureCategory] = None
    reason_summary: Optional[str] = None
    candidate_summaries: List[SkillSelectionCandidateSummary] = Field(
        default_factory=list
    )
    relation_ref_ids: List[str] = Field(default_factory=list)


class ContractRun(BaseModel):
    run_id: str
    session_id: Optional[str] = None
    owner_id: str
    source: str
    target_type: str = "prompt"
    target_id: Optional[str] = None
    state: P1RunState
    stage: P1RunStage
    environment: Optional[RunEnvironment] = None
    artifact_refs: List[ArtifactRef] = Field(default_factory=list)
    relation_refs: List[AuditRelationRef] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
    parent_run_id: Optional[str] = None


RUN_STATE_TO_CONTRACT = {
    RunState.queued: P1RunState.created,
    RunState.planning: P1RunState.planning,
    RunState.running: P1RunState.running,
    RunState.waiting_input: P1RunState.awaiting_confirmation,
    RunState.paused: P1RunState.paused,
    RunState.completed: P1RunState.completed,
    RunState.failed: P1RunState.failed,
    RunState.cancelled: P1RunState.cancelled,
}

RUN_STAGE_TO_CONTRACT = {
    RunStage.intent_parse: P1RunStage.intake,
    RunStage.plan_build: P1RunStage.confirm,
    RunStage.skill_resolve: P1RunStage.execute,
    RunStage.subagent_execute: P1RunStage.execute,
    RunStage.result_compose: P1RunStage.audit,
    RunStage.persist_asset: P1RunStage.audit,
    RunStage.done: P1RunStage.complete,
}


def run_to_contract(
    run: Run,
    *,
    session_id: Optional[str] = None,
    owner_id: Optional[str] = None,
    source: Optional[str] = None,
    target_type: str = "prompt",
    target_id: Optional[str] = None,
    artifact_refs: Optional[List[ArtifactRef]] = None,
    relation_refs: Optional[List[AuditRelationRef]] = None,
    environment: Optional[RunEnvironment] = None,
) -> ContractRun:
    return ContractRun(
        run_id=run.run_id,
        session_id=session_id,
        owner_id=owner_id or run.user_id or "default_user",
        source=source or run.entry_type,
        target_type=target_type,
        target_id=target_id,
        state=RUN_STATE_TO_CONTRACT[run.status],
        stage=RUN_STAGE_TO_CONTRACT[run.stage],
        environment=environment,
        artifact_refs=artifact_refs or [],
        relation_refs=relation_refs or [],
        created_at=run.started_at or run.updated_at or utc_now(),
        updated_at=run.updated_at or run.started_at or utc_now(),
    )
