from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any, Optional

from modules.audit_trace.store.run_store import RunStore
from modules.business_logic.models import SkillSelectionOutcome
from modules.business_logic.services.run_skill_selector import RunSkillSelectorService
from shared.schemas.run import (
    AuditRelationRef,
    AuditRelationType,
    Plan,
    Run,
    RunEventType,
    RunEventVisibility,
    SkillSelectionEventPayload,
    run_to_contract,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class RunLifecycleSkillSelector:
    """Run-owned adapter that applies selector results to persistence and audit."""

    def __init__(
        self,
        *,
        store: RunStore,
        event_emitter: Callable[..., dict[str, Any]],
        selector_service: type[RunSkillSelectorService] = RunSkillSelectorService,
    ) -> None:
        self._store = store
        self._event_emitter = event_emitter
        self._selector_service = selector_service

    def apply(
        self,
        *,
        run: Run,
        plan: Plan,
        session_id: Optional[str] = None,
    ) -> SkillSelectionOutcome:
        outcome = self._selector_service.select_for_run(
            run_goal=run.goal,
            plan_summary=plan.summary,
            plan_steps=plan.steps,
            shared_context=run.shared_context,
        )

        current_contract = run_to_contract(run)
        previous_skill_id = run.second_level_skill_id
        relation_ref_ids: list[str] = []

        if outcome.selected and outcome.selected_skill_id:
            run.second_level_skill_id = outcome.selected_skill_id
            run.updated_at = utc_now()
            self._store.update_run(run)

            relation = AuditRelationRef(
                relation_id=f"rel_{uuid.uuid4().hex}",
                run_id=run.run_id,
                from_type="run",
                from_id=run.run_id,
                to_type="skill",
                to_id=outcome.selected_skill_id,
                relation_type=AuditRelationType.uses_skill,
                visibility=RunEventVisibility.audit,
            )
            self._store.save_audit_relation_ref(relation)
            relation_ref_ids.append(relation.relation_id)

            payload = SkillSelectionEventPayload(
                plan_id=plan.plan_id,
                plan_version=plan.version,
                selected_skill_id=outcome.selected_skill_id,
                reason_summary=outcome.reason_summary,
                candidate_summaries=outcome.candidate_summaries,
                relation_ref_ids=relation_ref_ids,
            ).model_dump(mode="json")

            self._event_emitter(
                run.run_id,
                RunEventType.skill_selection_succeeded.value,
                session_id=session_id,
                stage=current_contract.stage.value,
                state=current_contract.state.value,
                payload=payload,
            )
            self._event_emitter(
                run.run_id,
                RunEventType.run_skill_bound.value,
                session_id=session_id,
                stage=current_contract.stage.value,
                state=current_contract.state.value,
                payload={
                    "plan_id": plan.plan_id,
                    "plan_version": plan.version,
                    "selected_skill_id": outcome.selected_skill_id,
                    "previous_skill_id": previous_skill_id,
                },
            )
            self._event_emitter(
                run.run_id,
                RunEventType.audit_relation_recorded.value,
                session_id=session_id,
                stage=current_contract.stage.value,
                state=current_contract.state.value,
                payload={
                    "relation_id": relation.relation_id,
                    "relation_type": relation.relation_type.value,
                    "to_type": relation.to_type,
                    "to_id": relation.to_id,
                },
            )
            return outcome

        run.second_level_skill_id = None
        run.updated_at = utc_now()
        self._store.update_run(run)

        failure_payload = SkillSelectionEventPayload(
            plan_id=plan.plan_id,
            plan_version=plan.version,
            failure_category=outcome.failure_category,
            reason_summary=outcome.reason_summary,
            candidate_summaries=outcome.candidate_summaries,
        ).model_dump(mode="json")
        self._event_emitter(
            run.run_id,
            RunEventType.skill_selection_failed.value,
            session_id=session_id,
            stage=current_contract.stage.value,
            state=current_contract.state.value,
            payload=failure_payload,
        )
        if previous_skill_id:
            self._event_emitter(
                run.run_id,
                RunEventType.run_skill_binding_cleared.value,
                session_id=session_id,
                stage=current_contract.stage.value,
                state=current_contract.state.value,
                payload={
                    "plan_id": plan.plan_id,
                    "plan_version": plan.version,
                    "previous_skill_id": previous_skill_id,
                    "failure_category": (
                        outcome.failure_category.value
                        if outcome.failure_category is not None
                        else None
                    ),
                },
            )
        return outcome
