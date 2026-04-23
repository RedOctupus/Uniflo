import uuid
from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional

from modules.audit_trace.store.run_store import RunStore
from modules.business_logic.services.approved_plan_executor import (
    ApprovedPlanExecutionResult,
    ApprovedPlanExecutor,
)
from modules.business_logic.services.executor import ExecutorService
from modules.business_logic.services.planner import PlannerService
from modules.orchestration.run.execution_bridge import ApprovedPlanExecutionBridge
from modules.orchestration.run.skill_selector import RunLifecycleSkillSelector
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
from shared.schemas.run import (
    AuditRelationRef,
    AuditRelationType,
    CheckpointEventPayload,
    ContractRun,
    CheckpointKind,
    CheckpointRecoveryAction,
    CheckpointRecoveryRequest,
    CheckpointStatus,
    ExecutionBridgeFailureCategory,
    P1RunStage,
    P1RunState,
    Plan,
    PlanAction,
    PlanActionRequest,
    PlanStatus,
    Run,
    RunCheckpoint,
    RunEventType,
    RunEventVisibility,
    RunStage,
    RunState,
    SharedContext,
    run_to_contract,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class RunEngine:
    def __init__(self, run_store: RunStore):
        self.store = run_store

    def _append_event(
        self,
        run_id: str,
        event_type: str,
        *,
        payload: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
        stage: Optional[str] = None,
        state: Optional[str] = None,
        visibility: RunEventVisibility = RunEventVisibility.audit,
    ) -> Dict[str, Any]:
        safe_payload = payload or {}
        return self.store.append_run_event(
            event_id=f"evt_{uuid.uuid4().hex}",
            run_id=run_id,
            session_id=session_id,
            event_type=event_type,
            stage=stage,
            state=state,
            payload=safe_payload,
            visibility=visibility.value,
        )

    @staticmethod
    def _validate_transition(
        current_state: RunState,
        current_stage: RunStage,
        next_state: RunState,
        next_stage: RunStage,
    ) -> None:
        allowed = {
            (RunState.queued, RunStage.intent_parse): {
                (RunState.planning, RunStage.plan_build),
                (RunState.running, RunStage.intent_parse),
                (RunState.cancelled, RunStage.done),
            },
            (RunState.planning, RunStage.plan_build): {
                (RunState.waiting_input, RunStage.plan_build),
                (RunState.failed, RunStage.done),
            },
            (RunState.waiting_input, RunStage.plan_build): {
                (RunState.running, RunStage.subagent_execute),
                (RunState.failed, RunStage.done),
                (RunState.cancelled, RunStage.done),
                (RunState.planning, RunStage.plan_build),
            },
            (RunState.running, RunStage.intent_parse): {
                (RunState.running, RunStage.plan_build),
                (RunState.paused, RunStage.intent_parse),
                (RunState.cancelled, RunStage.done),
            },
            (RunState.running, RunStage.plan_build): {
                (RunState.running, RunStage.subagent_execute),
                (RunState.paused, RunStage.plan_build),
                (RunState.cancelled, RunStage.done),
            },
            (RunState.running, RunStage.subagent_execute): {
                (RunState.completed, RunStage.done),
                (RunState.failed, RunStage.done),
            },
        }
        if (next_state, next_stage) not in allowed.get(
            (current_state, current_stage), set()
        ):
            raise ValueError(
                "Illegal run transition "
                f"{current_state.value}/{current_stage.value} -> "
                f"{next_state.value}/{next_stage.value}"
            )

    def _transition_run(
        self,
        run: Run,
        next_state: RunState,
        next_stage: RunStage,
        *,
        session_id: Optional[str] = None,
        force: bool = False,
    ) -> Run:
        old_state = run.status
        old_stage = run.stage
        if not force:
            self._validate_transition(old_state, old_stage, next_state, next_stage)

        run.status = next_state
        run.stage = next_stage
        run.updated_at = utc_now()
        if next_state in {RunState.completed, RunState.failed, RunState.cancelled}:
            run.finished_at = run.updated_at
        else:
            run.finished_at = None
        self.store.update_run(run)

        if old_state != next_state:
            self._append_event(
                run.run_id,
                RunEventType.run_state_changed.value,
                session_id=session_id,
                stage=run_to_contract(run).stage.value,
                state=run_to_contract(run).state.value,
                payload={"old_state": old_state.value, "new_state": next_state.value},
            )
        if old_stage != next_stage:
            self._append_event(
                run.run_id,
                RunEventType.run_stage_changed.value,
                session_id=session_id,
                stage=run_to_contract(run).stage.value,
                state=run_to_contract(run).state.value,
                payload={"old_stage": old_stage.value, "new_stage": next_stage.value},
            )
        return run

    def create_run(
        self,
        entry_type: str,
        goal: Optional[str] = None,
        second_level_skill_id: Optional[str] = None,
        user_id: Optional[str] = None,
        source_job_id: Optional[str] = None,
        initial_context: Optional[SharedContext] = None,
    ) -> Run:
        run_id = f"run_{uuid.uuid4().hex}"
        now = utc_now()

        run = Run(
            run_id=run_id,
            entry_type=entry_type,
            second_level_skill_id=second_level_skill_id,
            user_id=user_id,
            source_job_id=source_job_id,
            goal=goal,
            status=RunState.queued,
            stage=RunStage.intent_parse,
            shared_context=initial_context or SharedContext(goal=goal),
            started_at=now,
            updated_at=now,
        )

        self.store.create_run(run)
        self._append_event(
            run_id,
            "run_created",
            payload={
                "status": run.status.value,
                "stage": run.stage.value,
                "entry_type": entry_type,
            },
        )

        return run

    def create_run_for_task(
        self,
        task: str,
        *,
        session_id: Optional[str] = None,
        owner_id: str = "default_user",
        source: str = "chat",
        target_type: str = "prompt",
    ) -> Dict[str, Any]:
        if not task.strip():
            raise ValueError("task cannot be empty")
        if source not in {"chat", "api", "skill", "create"}:
            raise ValueError("unsupported run source")
        if target_type not in {"prompt", "skill", "artifact", "plan"}:
            raise ValueError("unsupported run target_type")

        run = self.create_run(
            entry_type=source,
            goal=task.strip(),
            user_id=owner_id,
            initial_context=SharedContext(goal=task.strip()),
        )
        self._append_event(
            run.run_id,
            RunEventType.run_created.value,
            session_id=session_id,
            stage=P1RunStage.intake.value,
            state=P1RunState.created.value,
            payload={"source": source, "target_type": target_type},
        )
        self._append_event(
            run.run_id,
            RunEventType.message_received.value,
            session_id=session_id,
            stage=P1RunStage.intake.value,
            state=P1RunState.created.value,
            payload={"content_summary": task.strip()[:200], "role": "user"},
            visibility=RunEventVisibility.user,
        )

        run = self._transition_run(
            run, RunState.planning, RunStage.plan_build, session_id=session_id
        )
        plan = PlannerService.build_plan(run.run_id, task.strip())
        self.store.save_plan(plan)

        relation = AuditRelationRef(
            relation_id=f"rel_{uuid.uuid4().hex}",
            run_id=run.run_id,
            from_type="run",
            from_id=run.run_id,
            to_type="plan",
            to_id=plan.plan_id,
            relation_type=AuditRelationType.has_plan,
            visibility=RunEventVisibility.audit,
        )
        self.store.save_audit_relation_ref(relation)
        self._append_event(
            run.run_id,
            RunEventType.audit_relation_recorded.value,
            session_id=session_id,
            stage=P1RunStage.plan.value,
            state=P1RunState.planning.value,
            payload={"relation_id": relation.relation_id, "relation_type": "has_plan"},
        )
        self._append_event(
            run.run_id,
            RunEventType.plan_created.value,
            session_id=session_id,
            stage=P1RunStage.plan.value,
            state=P1RunState.planning.value,
            payload={
                "plan_id": plan.plan_id,
                "version": plan.version,
                "planner_mode": (
                    plan.planner_mode.value if plan.planner_mode is not None else None
                ),
                "planner_fallback_reason": (
                    plan.planner_fallback_reason.value
                    if plan.planner_fallback_reason is not None
                    else None
                ),
            },
        )

        run = self._transition_run(
            run, RunState.waiting_input, RunStage.plan_build, session_id=session_id
        )
        run = self._apply_selection_hook(
            run=run,
            plan=plan,
            session_id=session_id,
        )
        return {
            "run": self.to_contract_run(
                run,
                session_id=session_id,
                owner_id=owner_id,
                source=source,
                target_type=target_type,
            ),
            "plan": plan,
        }

    def to_contract_run(
        self,
        run: Run,
        *,
        session_id: Optional[str] = None,
        owner_id: Optional[str] = None,
        source: Optional[str] = None,
        target_type: str = "prompt",
    ) -> ContractRun:
        return run_to_contract(
            run,
            session_id=session_id,
            owner_id=owner_id,
            source=source,
            target_type=target_type,
            artifact_refs=self.store.list_artifact_refs(run.run_id),
            relation_refs=self.store.list_audit_relation_refs(run.run_id),
        )

    def get_latest_plan(self, run_id: str) -> Optional[Plan]:
        return self.store.get_latest_plan(run_id)

    def get_contract_run_status(self, run_id: str) -> ContractRun:
        run = self.store.get_run(run_id)
        if not run:
            raise LookupError(f"Run {run_id} not found")
        return self.to_contract_run(
            run,
            session_id=self._session_id_for_run(run_id),
            owner_id=run.user_id,
            source=run.entry_type,
            target_type="prompt",
        )

    def get_current_plan(self, run_id: str) -> Plan:
        if not self.store.get_run(run_id):
            raise LookupError(f"Run {run_id} not found")
        plan = self.store.get_latest_plan(run_id)
        if not plan:
            raise LookupError(f"Plan for run {run_id} not found")
        return plan

    def get_event_timeline(self, run_id: str) -> List[Dict[str, Any]]:
        if not self.store.get_run(run_id):
            raise LookupError(f"Run {run_id} not found")
        return [self._safe_event(event) for event in self.store.list_run_events(run_id)]

    def get_audit_summary(self, run_id: str) -> Dict[str, Any]:
        if not self.store.get_run(run_id):
            raise LookupError(f"Run {run_id} not found")
        return {
            "run_id": run_id,
            "checkpoints": [
                self._checkpoint_summary(checkpoint)
                for checkpoint in self.store.get_run_checkpoints(run_id)
            ],
            "artifact_refs": [
                artifact.model_dump(mode="json")
                for artifact in self.store.list_artifact_refs(run_id)
            ],
            "relation_refs": [
                relation.model_dump(mode="json")
                for relation in self.store.list_audit_relation_refs(run_id)
            ],
        }

    def _session_id_for_run(self, run_id: str) -> Optional[str]:
        for event in self.store.list_run_events(run_id):
            if event.get("session_id"):
                return event["session_id"]
        return None

    def _safe_event(self, event: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "event_id": event["event_id"],
            "run_id": event["run_id"],
            "session_id": event.get("session_id"),
            "event_type": event["event_type"],
            "stage": event.get("stage"),
            "state": event.get("state"),
            "seq": event["seq"],
            "timestamp": event["timestamp"],
            "payload": self._safe_payload(event.get("payload") or {}),
            "visibility": event.get("visibility") or RunEventVisibility.audit.value,
        }

    def _safe_payload(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {key: self._safe_payload(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._safe_payload(item) for item in value]
        if isinstance(value, str):
            return self._redact_and_bound(value)
        return value

    @staticmethod
    def _redact_and_bound(value: str) -> str:
        redacted = re.sub(r"/Users/[^\s\"']+", "[redacted_path]", value)
        redacted = re.sub(r"sk-[A-Za-z0-9_-]{8,}", "[redacted_token]", redacted)
        redacted = re.sub(
            r"(?i)(api[_-]?key|token|secret)[=:][^\s\"']+",
            r"\1=[redacted]",
            redacted,
        )
        return redacted[:240]

    def _validate_plan_action(self, request: PlanActionRequest) -> tuple[Run, Plan]:
        run = self.store.get_run(request.run_id)
        if not run:
            raise LookupError(f"Run {request.run_id} not found")

        plan = self.store.get_plan(request.plan_id)
        if not plan:
            raise LookupError(f"Plan {request.plan_id} not found")
        if plan.run_id != request.run_id:
            raise ValueError("plan_id does not belong to run_id")
        if plan.version != request.version:
            raise ValueError("stale plan version")
        if request.action == PlanAction.edit:
            raise NotImplementedError("plan edit is deferred for this slice")
        if request.action not in {
            PlanAction.approve,
            PlanAction.reject,
            PlanAction.replan,
        }:
            raise ValueError("unsupported plan action")
        if plan.status != PlanStatus.awaiting_confirmation:
            raise ValueError(
                f"plan action {request.action.value} is not valid for status "
                f"{plan.status.value}"
            )
        if run.status != RunState.waiting_input or run.stage != RunStage.plan_build:
            raise ValueError("run is not awaiting plan confirmation")
        return run, plan

    @staticmethod
    def _event_summary(event: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "event_id": event["event_id"],
            "run_id": event["run_id"],
            "event_type": event["event_type"],
            "seq": event["seq"],
            "visibility": event["visibility"],
        }

    @staticmethod
    def _safe_reason_summary(reason: Optional[str]) -> Optional[str]:
        if not reason:
            return None
        normalized = " ".join(reason.strip().split())
        return normalized[:240] if normalized else None

    def _checkpoint_contract_view(self, checkpoint: RunCheckpoint) -> Dict[str, Optional[str]]:
        if checkpoint.state is None:
            return {
                "state": None,
                "stage": checkpoint.stage.value,
            }
        shadow_run = Run(
            run_id=checkpoint.run_id,
            entry_type="checkpoint",
            status=checkpoint.state,
            stage=checkpoint.stage,
            shared_context=checkpoint.shared_context_snapshot,
        )
        contract = run_to_contract(shadow_run)
        return {"state": contract.state.value, "stage": contract.stage.value}

    def _checkpoint_summary(self, checkpoint: RunCheckpoint) -> Dict[str, Any]:
        contract_view = self._checkpoint_contract_view(checkpoint)
        return {
            "checkpoint_id": checkpoint.checkpoint_id,
            "run_id": checkpoint.run_id,
            "plan_id": checkpoint.plan_id,
            "plan_version": checkpoint.plan_version,
            "checkpoint_kind": checkpoint.checkpoint_kind.value,
            "stage": contract_view["stage"],
            "state": contract_view["state"],
            "status": checkpoint.status.value,
            "summary": checkpoint.summary,
            "recovery_action": checkpoint.recovery_action.value,
            "recovery_eligible": checkpoint.recovery_eligible,
            "recovery_reason": checkpoint.recovery_reason,
            "artifact_ref_ids": checkpoint.artifact_ref_ids,
            "relation_ref_ids": checkpoint.relation_ref_ids,
            "created_at": checkpoint.created_at,
            "superseded_at": checkpoint.superseded_at,
        }

    def _create_checkpoint(
        self,
        *,
        run: Run,
        plan: Optional[Plan],
        checkpoint_kind: CheckpointKind,
        summary: str,
        recovery_action: CheckpointRecoveryAction = CheckpointRecoveryAction.none,
        recovery_eligible: bool = False,
        recovery_reason: Optional[str] = None,
        status: CheckpointStatus = CheckpointStatus.available,
        artifact_ref_ids: Optional[List[str]] = None,
        relation_ref_ids: Optional[List[str]] = None,
        session_id: Optional[str] = None,
    ) -> RunCheckpoint:
        checkpoint = RunCheckpoint(
            checkpoint_id=f"chk_{uuid.uuid4().hex}",
            run_id=run.run_id,
            plan_id=plan.plan_id if plan is not None else None,
            plan_version=plan.version if plan is not None else None,
            checkpoint_kind=checkpoint_kind,
            stage=run.stage,
            state=run.status,
            status=status,
            summary=self._safe_reason_summary(summary),
            recovery_action=recovery_action,
            recovery_eligible=recovery_eligible,
            recovery_reason=self._safe_reason_summary(recovery_reason),
            shared_context_snapshot=(
                run.shared_context.model_copy(deep=True)
                if hasattr(run.shared_context, "model_copy")
                else run.shared_context.copy(deep=True)
            ),
            artifact_ref_ids=artifact_ref_ids or [],
            relation_ref_ids=relation_ref_ids or [],
            created_at=utc_now(),
        )
        self.store.save_run_checkpoint(checkpoint)
        contract_view = self._checkpoint_contract_view(checkpoint)
        payload = CheckpointEventPayload(
            checkpoint_id=checkpoint.checkpoint_id,
            plan_id=checkpoint.plan_id,
            plan_version=checkpoint.plan_version,
            checkpoint_kind=checkpoint.checkpoint_kind,
            status=checkpoint.status,
            recovery_action=checkpoint.recovery_action,
            recovery_eligible=checkpoint.recovery_eligible,
            reason_summary=checkpoint.recovery_reason or checkpoint.summary,
        ).model_dump(mode="json", exclude_none=True)
        self._append_event(
            run.run_id,
            RunEventType.checkpoint_created.value,
            session_id=session_id,
            stage=contract_view["stage"],
            state=contract_view["state"],
            payload=payload,
        )
        return checkpoint

    def apply_plan_action(self, request: PlanActionRequest) -> Dict[str, Any]:
        run, plan = self._validate_plan_action(request)
        reason_summary = self._safe_reason_summary(request.reason)
        contract_before = self.to_contract_run(run)

        self._append_event(
            request.run_id,
            RunEventType.plan_action_requested.value,
            stage=contract_before.stage.value,
            state=contract_before.state.value,
            payload={
                "plan_id": plan.plan_id,
                "version": plan.version,
                "action": request.action.value,
                "requested_by": request.requested_by,
                "reason_summary": reason_summary,
            },
        )

        if request.action == PlanAction.approve:
            self.store.update_plan_status(plan.plan_id, PlanStatus.approved)
            plan = self.store.get_plan(plan.plan_id) or plan
            action_event = self._append_event(
                run.run_id,
                RunEventType.plan_approved.value,
                stage=contract_before.stage.value,
                state=contract_before.state.value,
                payload={"plan_id": plan.plan_id, "version": plan.version},
            )
            self._create_checkpoint(
                run=run,
                plan=plan,
                checkpoint_kind=CheckpointKind.approval_boundary,
                summary="Last approved execution boundary.",
                recovery_action=CheckpointRecoveryAction.re_enter_execution_bridge,
                recovery_eligible=True,
                recovery_reason="Latest approved boundary can re-enter execution.",
            )
            bridge_result = self._build_execution_bridge().start(run=run, plan=plan)
            run = self._apply_approved_bridge_result(
                run=run,
                plan=plan,
                bridge_result=bridge_result,
            )
            contract_run = self.to_contract_run(run)
            return {
                "run": contract_run,
                "plan": plan,
                "event": self._event_summary(action_event),
            }

        if request.action == PlanAction.reject:
            self.store.update_plan_status(plan.plan_id, PlanStatus.rejected)
            plan = self.store.get_plan(plan.plan_id) or plan
            run = self._transition_run(run, RunState.cancelled, RunStage.done)
            contract_run = self.to_contract_run(run)
            action_event = self._append_event(
                run.run_id,
                RunEventType.plan_rejected.value,
                stage=contract_run.stage.value,
                state=contract_run.state.value,
                payload={
                    "plan_id": plan.plan_id,
                    "version": plan.version,
                    "reason_summary": reason_summary,
                },
            )
            return {
                "run": contract_run,
                "plan": plan,
                "event": self._event_summary(action_event),
            }

        if request.action == PlanAction.replan:
            self.store.update_plan_status(plan.plan_id, PlanStatus.replanning)
            run = self._transition_run(run, RunState.planning, RunStage.plan_build)
            new_plan = PlannerService.build_plan(
                run.run_id,
                run.goal or request.reason or "Replan requested",
                version=plan.version + 1,
                mode="replan",
                replan_reason=reason_summary,
                previous_plan=plan,
            )
            new_plan.supersedes_plan_id = plan.plan_id
            self.store.save_plan(new_plan)
            self.store.supersede_plan(plan.plan_id, new_plan.plan_id)

            relation = AuditRelationRef(
                relation_id=f"rel_{uuid.uuid4().hex}",
                run_id=run.run_id,
                from_type="plan",
                from_id=plan.plan_id,
                to_type="plan",
                to_id=new_plan.plan_id,
                relation_type=AuditRelationType.has_plan,
                visibility=RunEventVisibility.audit,
            )
            self.store.save_audit_relation_ref(relation)
            self.store.invalidate_checkpoints_for_run(
                run.run_id,
                recovery_reason="Checkpoint invalidated by replanned execution boundary.",
            )
            run = self._transition_run(run, RunState.waiting_input, RunStage.plan_build)
            contract_run = self.to_contract_run(run)
            action_event = self._append_event(
                run.run_id,
                RunEventType.plan_replanned.value,
                stage=contract_run.stage.value,
                state=contract_run.state.value,
                payload={
                    "old_plan_id": plan.plan_id,
                    "new_plan_id": new_plan.plan_id,
                    "old_version": plan.version,
                    "new_version": new_plan.version,
                    "reason_summary": reason_summary,
                    "planner_mode": (
                        new_plan.planner_mode.value
                        if new_plan.planner_mode is not None
                        else None
                    ),
                    "planner_fallback_reason": (
                        new_plan.planner_fallback_reason.value
                        if new_plan.planner_fallback_reason is not None
                        else None
                    ),
                },
            )
            run = self._apply_selection_hook(run=run, plan=new_plan)
            contract_run = self.to_contract_run(run)
            return {
                "run": contract_run,
                "plan": new_plan,
                "event": self._event_summary(action_event),
            }

        raise ValueError("unsupported plan action")

    def recover_from_checkpoint(
        self,
        request: CheckpointRecoveryRequest,
    ) -> Dict[str, Any]:
        run = self.store.get_run(request.run_id)
        if not run:
            raise LookupError(f"Run {request.run_id} not found")
        plan = self.store.get_latest_plan(request.run_id)
        if not plan:
            raise LookupError(f"Plan for run {request.run_id} not found")
        if plan.status != PlanStatus.approved:
            raise ValueError("current plan is not recoverable because it is not approved")
        checkpoints = self.store.get_run_checkpoints(request.run_id)
        checkpoint = next(
            (item for item in checkpoints if item.checkpoint_id == request.checkpoint_id),
            None,
        )
        if checkpoint is None:
            raise LookupError(
                f"Checkpoint {request.checkpoint_id} not found for run {request.run_id}"
            )
        if checkpoint.run_id != request.run_id:
            raise ValueError("checkpoint does not belong to run")
        latest_checkpoint = self.store.get_latest_eligible_checkpoint(
            run_id=request.run_id,
            plan_id=plan.plan_id,
            plan_version=plan.version,
        )
        if latest_checkpoint is None:
            raise ValueError("no eligible recovery checkpoint exists for the current plan")
        if latest_checkpoint.checkpoint_id != checkpoint.checkpoint_id:
            raise ValueError("checkpoint is not the latest eligible recovery boundary")
        if checkpoint.status != CheckpointStatus.available or not checkpoint.recovery_eligible:
            raise ValueError("checkpoint is not recovery eligible")
        if checkpoint.plan_id != plan.plan_id or checkpoint.plan_version != plan.version:
            raise ValueError("checkpoint belongs to a stale or superseded plan version")
        if run.status == RunState.completed:
            raise ValueError("completed runs do not support checkpoint recovery")
        if run.status != RunState.failed:
            raise ValueError("checkpoint recovery is only supported for failed runs")

        before = self.to_contract_run(run)
        self._append_event(
            run.run_id,
            RunEventType.checkpoint_recovery_requested.value,
            stage=before.stage.value,
            state=before.state.value,
            payload=CheckpointEventPayload(
                checkpoint_id=checkpoint.checkpoint_id,
                plan_id=checkpoint.plan_id,
                plan_version=checkpoint.plan_version,
                checkpoint_kind=checkpoint.checkpoint_kind,
                status=checkpoint.status,
                recovery_action=checkpoint.recovery_action,
                recovery_eligible=checkpoint.recovery_eligible,
                reason_summary=f"Recovery requested by {request.requested_by}.",
            ).model_dump(mode="json", exclude_none=True),
        )

        run.shared_context = (
            checkpoint.shared_context_snapshot.model_copy(deep=True)
            if hasattr(checkpoint.shared_context_snapshot, "model_copy")
            else checkpoint.shared_context_snapshot.copy(deep=True)
        )
        run = self._transition_run(
            run,
            RunState.waiting_input,
            RunStage.plan_build,
            force=True,
        )
        recovered_event = self._append_event(
            run.run_id,
            RunEventType.checkpoint_recovered.value,
            stage=run_to_contract(run).stage.value,
            state=run_to_contract(run).state.value,
            payload=CheckpointEventPayload(
                checkpoint_id=checkpoint.checkpoint_id,
                plan_id=checkpoint.plan_id,
                plan_version=checkpoint.plan_version,
                checkpoint_kind=checkpoint.checkpoint_kind,
                status=checkpoint.status,
                recovery_action=checkpoint.recovery_action,
                recovery_eligible=checkpoint.recovery_eligible,
                reason_summary="Recovered to the latest approved execution boundary.",
            ).model_dump(mode="json", exclude_none=True),
        )
        bridge_result = self._build_execution_bridge().start(run=run, plan=plan)
        run = self._apply_approved_bridge_result(
            run=run,
            plan=plan,
            bridge_result=bridge_result,
        )
        return {
            "run": self.to_contract_run(run),
            "plan": plan,
            "event": self._event_summary(recovered_event),
        }

    def _build_execution_bridge(self) -> ApprovedPlanExecutionBridge:
        skill_engine = SkillEngineExecuteTool()
        skill_engine.bind_tool_collection(ToolCollection(DataIngestFetchTool()))
        executor_service = ExecutorService(skill_engine)
        return ApprovedPlanExecutionBridge(
            ApprovedPlanExecutor(executor_service=executor_service)
        )

    def _build_run_skill_selector(self) -> RunLifecycleSkillSelector:
        return RunLifecycleSkillSelector(
            store=self.store,
            event_emitter=self._append_event,
        )

    def _apply_selection_hook(
        self,
        *,
        run: Run,
        plan: Plan,
        session_id: Optional[str] = None,
    ) -> Run:
        self._build_run_skill_selector().apply(
            run=run,
            plan=plan,
            session_id=session_id,
        )
        return self.store.get_run(run.run_id) or run

    def _emit_execution_lifecycle_events(
        self, *, run: Run, bridge_result: ApprovedPlanExecutionResult
    ) -> None:
        contract_run = run_to_contract(run)
        for lifecycle_event in bridge_result.lifecycle_events:
            self._append_event(
                run.run_id,
                lifecycle_event["event_type"],
                stage=contract_run.stage.value,
                state=contract_run.state.value,
                payload=lifecycle_event.get("payload") or {},
            )

    def _persist_bridge_refs(
        self, *, run: Run, bridge_result: ApprovedPlanExecutionResult
    ) -> None:
        if bridge_result.artifact_refs:
            self.store.save_artifact_refs(bridge_result.artifact_refs)
            for artifact_ref in bridge_result.artifact_refs:
                self._append_event(
                    run.run_id,
                    RunEventType.artifact_created.value,
                    stage=run_to_contract(run).stage.value,
                    state=run_to_contract(run).state.value,
                    payload={
                        "artifact_id": artifact_ref.artifact_id,
                        "artifact_type": artifact_ref.artifact_type.value,
                        "title": artifact_ref.title,
                    },
                )
        if bridge_result.relation_refs:
            self.store.save_audit_relation_refs(bridge_result.relation_refs)
            for relation_ref in bridge_result.relation_refs:
                self._append_event(
                    run.run_id,
                    RunEventType.audit_relation_recorded.value,
                    stage=run_to_contract(run).stage.value,
                    state=run_to_contract(run).state.value,
                    payload={
                        "relation_id": relation_ref.relation_id,
                        "relation_type": relation_ref.relation_type.value,
                        "to_type": relation_ref.to_type,
                        "to_id": relation_ref.to_id,
                    },
                )

    def _apply_approved_bridge_result(
        self,
        *,
        run: Run,
        plan: Plan,
        bridge_result: ApprovedPlanExecutionResult,
    ) -> Run:
        if bridge_result.started:
            run = self._transition_run(run, RunState.running, RunStage.subagent_execute)
            self._emit_execution_lifecycle_events(run=run, bridge_result=bridge_result)
            self._persist_bridge_refs(run=run, bridge_result=bridge_result)
            artifact_ref_ids = [
                artifact_ref.artifact_id for artifact_ref in bridge_result.artifact_refs
            ]
            relation_ref_ids = [
                relation_ref.relation_id for relation_ref in bridge_result.relation_refs
            ]
            self._create_checkpoint(
                run=run,
                plan=plan,
                checkpoint_kind=CheckpointKind.execution_boundary,
                summary="Execution bridge started with bounded run context.",
                recovery_action=CheckpointRecoveryAction.none,
                recovery_eligible=False,
                recovery_reason="Recover from the latest approved boundary instead of mid-execution state.",
                artifact_ref_ids=artifact_ref_ids,
                relation_ref_ids=relation_ref_ids,
            )
            if bridge_result.completed:
                run.result_summary = bridge_result.result_summary
                run = self._transition_run(run, RunState.completed, RunStage.done)
                self._create_checkpoint(
                    run=run,
                    plan=plan,
                    checkpoint_kind=CheckpointKind.completion_boundary,
                    summary="Execution completed and the run reached a terminal boundary.",
                    recovery_action=CheckpointRecoveryAction.none,
                    recovery_eligible=False,
                    recovery_reason="Completed runs do not support checkpoint recovery.",
                    artifact_ref_ids=artifact_ref_ids,
                    relation_ref_ids=relation_ref_ids,
                )
                self._append_event(
                    run.run_id,
                    RunEventType.run_completed.value,
                    stage=run_to_contract(run).stage.value,
                    state=run_to_contract(run).state.value,
                    payload={"result_summary": bridge_result.result_summary},
                )
                return run

            if bridge_result.failure_category is None:
                return run

            run = self._transition_run(run, RunState.failed, RunStage.done)
            self._create_checkpoint(
                run=run,
                plan=plan,
                checkpoint_kind=CheckpointKind.failure_boundary,
                summary="Execution failed after entering the execution bridge.",
                recovery_action=CheckpointRecoveryAction.retry_execution_from_approved_boundary,
                recovery_eligible=False,
                recovery_reason="Recover from the latest approved boundary checkpoint.",
                artifact_ref_ids=artifact_ref_ids,
                relation_ref_ids=relation_ref_ids,
            )
            self._append_event(
                run.run_id,
                RunEventType.run_failed.value,
                stage=run_to_contract(run).stage.value,
                state=run_to_contract(run).state.value,
                payload={
                    "failure_category": (
                        bridge_result.failure_category.value
                        if bridge_result.failure_category is not None
                        else ExecutionBridgeFailureCategory.runtime_failure.value
                    ),
                    "reason_summary": bridge_result.failure_summary,
                },
            )
            return run

        run = self._transition_run(run, RunState.failed, RunStage.done)
        self._create_checkpoint(
            run=run,
            plan=plan,
            checkpoint_kind=CheckpointKind.failure_boundary,
            summary="Execution failed before the execution bridge could start.",
            recovery_action=CheckpointRecoveryAction.retry_execution_from_approved_boundary,
            recovery_eligible=False,
            recovery_reason="Recover from the latest approved boundary checkpoint.",
        )
        self._append_event(
            run.run_id,
            RunEventType.run_failed.value,
            stage=run_to_contract(run).stage.value,
            state=run_to_contract(run).state.value,
            payload={
                "failure_category": (
                    bridge_result.failure_category.value
                    if bridge_result.failure_category is not None
                    else ExecutionBridgeFailureCategory.bridge_unavailable.value
                ),
                "reason_summary": bridge_result.failure_summary,
            },
        )
        return run

    def advance_run(self, run_id: str, payload: Optional[Dict[str, Any]] = None) -> Run:
        run = self.store.get_run(run_id)
        if not run:
            raise ValueError(f"Run {run_id} not found")

        if run.status == RunState.queued:
            run.status = RunState.running
            run.stage = RunStage.intent_parse
            run.updated_at = utc_now()
            self.store.update_run(run)

            self.store.append_run_event(
                event_id=f"evt_{uuid.uuid4().hex}",
                run_id=run_id,
                event_type="run_advanced",
                payload={
                    "status": run.status.value,
                    "stage": run.stage.value,
                    "details": "Advanced from queued to running",
                },
            )
        elif run.status == RunState.running:
            # Dummy transition for minimum skeleton: intent_parse -> plan_build
            if run.stage == RunStage.intent_parse:
                run.stage = RunStage.plan_build
                run.updated_at = utc_now()
                self.store.update_run(run)

                self.store.append_run_event(
                    event_id=f"evt_{uuid.uuid4().hex}",
                    run_id=run_id,
                    event_type="stage_changed",
                    payload={"old_stage": "intent_parse", "new_stage": run.stage.value},
                )

                # Save checkpoint at plan_build stage
                checkpoint = RunCheckpoint(
                    checkpoint_id=f"chk_{uuid.uuid4().hex}",
                    run_id=run_id,
                    stage=run.stage,
                    shared_context_snapshot=(
                        run.shared_context.model_copy(deep=True)
                        if hasattr(run.shared_context, "model_copy")
                        else run.shared_context.copy(deep=True)
                    ),
                    created_at=utc_now(),
                )
                self.store.save_run_checkpoint(checkpoint)

            elif run.stage == RunStage.plan_build:
                run.stage = RunStage.subagent_execute
                run.updated_at = utc_now()
                self.store.update_run(run)

                self.store.append_run_event(
                    event_id=f"evt_{uuid.uuid4().hex}",
                    run_id=run_id,
                    event_type="stage_changed",
                    payload={"old_stage": "plan_build", "new_stage": run.stage.value},
                )

                # Save checkpoint at subagent_execute stage
                checkpoint = RunCheckpoint(
                    checkpoint_id=f"chk_{uuid.uuid4().hex}",
                    run_id=run_id,
                    stage=run.stage,
                    shared_context_snapshot=(
                        run.shared_context.model_copy(deep=True)
                        if hasattr(run.shared_context, "model_copy")
                        else run.shared_context.copy(deep=True)
                    ),
                    created_at=utc_now(),
                )
                self.store.save_run_checkpoint(checkpoint)

        return run

    def pause_run(self, run_id: str) -> Run:
        run = self.store.get_run(run_id)
        if not run:
            raise ValueError(f"Run {run_id} not found")

        if run.status in [
            RunState.running,
            RunState.queued,
            RunState.planning,
            RunState.waiting_input,
        ]:
            run.status = RunState.paused
            run.updated_at = utc_now()
            self.store.update_run(run)
            self.store.append_run_event(
                event_id=f"evt_{uuid.uuid4().hex}",
                run_id=run_id,
                event_type="run_paused",
                payload={"status": run.status.value, "stage": run.stage.value},
            )
        return run

    def resume_run(self, run_id: str) -> Run:
        run = self.store.get_run(run_id)
        if not run:
            raise ValueError(f"Run {run_id} not found")

        if run.status == RunState.paused:
            run.status = RunState.running
            run.updated_at = utc_now()
            self.store.update_run(run)
            self.store.append_run_event(
                event_id=f"evt_{uuid.uuid4().hex}",
                run_id=run_id,
                event_type="run_resumed",
                payload={"status": run.status.value, "stage": run.stage.value},
            )
        return run

    def terminate_run(self, run_id: str) -> Run:
        run = self.store.get_run(run_id)
        if not run:
            raise ValueError(f"Run {run_id} not found")

        if run.status not in [RunState.completed, RunState.failed, RunState.cancelled]:
            run.status = RunState.cancelled
            run.updated_at = utc_now()
            run.finished_at = utc_now()
            self.store.update_run(run)
            self.store.append_run_event(
                event_id=f"evt_{uuid.uuid4().hex}",
                run_id=run_id,
                event_type="run_terminated",
                payload={"status": run.status.value, "stage": run.stage.value},
            )
        return run

    def resume_run_from_checkpoint(self, run_id: str, checkpoint_id: str) -> Run:
        run = self.store.get_run(run_id)
        if not run:
            raise ValueError(f"Run {run_id} not found")

        checkpoints = self.store.get_run_checkpoints(run_id)
        checkpoint = next(
            (c for c in checkpoints if c.checkpoint_id == checkpoint_id), None
        )
        if not checkpoint:
            raise ValueError(f"Checkpoint {checkpoint_id} not found for run {run_id}")

        run.status = RunState.running
        run.stage = checkpoint.stage
        run.shared_context = (
            checkpoint.shared_context_snapshot.model_copy(deep=True)
            if hasattr(checkpoint.shared_context_snapshot, "model_copy")
            else checkpoint.shared_context_snapshot.copy(deep=True)
        )
        run.updated_at = utc_now()

        self.store.update_run(run)
        self.store.append_run_event(
            event_id=f"evt_{uuid.uuid4().hex}",
            run_id=run_id,
            event_type="run_resumed_from_checkpoint",
            payload={
                "status": run.status.value,
                "stage": run.stage.value,
                "checkpoint_id": checkpoint_id,
            },
        )
        return run

    def get_run(self, run_id: str) -> Optional[Run]:
        return self.store.get_run(run_id)

    def get_run_events(self, run_id: str) -> List[Dict[str, Any]]:
        return self.store.list_run_events(run_id)

    def get_run_checkpoints(self, run_id: str) -> List[RunCheckpoint]:
        return self.store.get_run_checkpoints(run_id)
