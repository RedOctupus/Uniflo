import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from modules.audit_trace.store.run_store import RunStore
from modules.business_logic.services.planner import PlannerService
from shared.schemas.run import (
    AuditRelationRef,
    AuditRelationType,
    ContractRun,
    P1RunStage,
    P1RunState,
    Plan,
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
    ) -> Run:
        old_state = run.status
        old_stage = run.stage
        self._validate_transition(old_state, old_stage, next_state, next_stage)

        run.status = next_state
        run.stage = next_stage
        run.updated_at = utc_now()
        if next_state in {RunState.completed, RunState.failed, RunState.cancelled}:
            run.finished_at = run.updated_at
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
        plan = PlannerService.build_minimum_plan(run.run_id, task.strip())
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
            payload={"plan_id": plan.plan_id, "version": plan.version},
        )

        run = self._transition_run(
            run, RunState.waiting_input, RunStage.plan_build, session_id=session_id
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
