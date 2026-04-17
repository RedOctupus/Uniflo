import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from modules.audit_trace.store.run_store import RunStore
from shared.schemas.run import Run, RunCheckpoint, RunStage, RunState, SharedContext


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class RunEngine:
    def __init__(self, run_store: RunStore):
        self.store = run_store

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
        self.store.append_run_event(
            event_id=f"evt_{uuid.uuid4().hex}",
            run_id=run_id,
            event_type="run_created",
            payload={
                "status": run.status.value,
                "stage": run.stage.value,
                "entry_type": entry_type,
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
