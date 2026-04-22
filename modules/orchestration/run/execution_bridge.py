from __future__ import annotations

from typing import Optional

from modules.business_logic.services.approved_plan_executor import (
    ApprovedPlanExecutionResult,
    ApprovedPlanExecutor,
)
from shared.schemas.run import (
    ExecutionBridgeFailureCategory,
    Plan,
    PlanStatus,
    Run,
    RunEventType,
)


class ApprovedPlanExecutionBridge:
    """Run-owned entry for the minimum approved-plan execution bridge."""

    def __init__(self, executor: Optional[ApprovedPlanExecutor] = None) -> None:
        self._executor = executor

    def start(self, *, run: Run, plan: Plan) -> ApprovedPlanExecutionResult:
        if self._executor is None:
            return self._with_lifecycle_events(
                ApprovedPlanExecutionResult(
                    failure_category=ExecutionBridgeFailureCategory.bridge_unavailable,
                    failure_summary="Approved plan execution bridge is unavailable.",
                ),
                plan=plan,
            )
        if plan.run_id != run.run_id:
            return self._with_lifecycle_events(
                ApprovedPlanExecutionResult(
                    failure_category=ExecutionBridgeFailureCategory.unsupported_plan,
                    failure_summary="Approved plan does not match the current run.",
                ),
                plan=plan,
            )
        if plan.status != PlanStatus.approved:
            return self._with_lifecycle_events(
                ApprovedPlanExecutionResult(
                    failure_category=ExecutionBridgeFailureCategory.unsupported_plan,
                    failure_summary="Plan must be approved before execution.",
                ),
                plan=plan,
            )
        return self._with_lifecycle_events(self._executor.execute(run=run, plan=plan), plan=plan)

    def _with_lifecycle_events(
        self,
        result: ApprovedPlanExecutionResult,
        *,
        plan: Plan,
    ) -> ApprovedPlanExecutionResult:
        events: list[dict[str, object]] = []
        if result.started:
            events.append(
                {
                    "event_type": RunEventType.execution_started.value,
                    "payload": {
                        "plan_id": plan.plan_id,
                        "plan_version": plan.version,
                    },
                }
            )
        for step in result.step_results:
            events.append(
                {
                    "event_type": RunEventType.execution_step_started.value,
                    "payload": {
                        "plan_id": plan.plan_id,
                        "plan_version": plan.version,
                        "step_id": step.step_id,
                        "plan_step_id": step.plan_step_id,
                        "step_title": step.title,
                    },
                }
            )
            if step.status == "completed":
                events.append(
                    {
                        "event_type": RunEventType.execution_step_completed.value,
                        "payload": {
                            "plan_id": plan.plan_id,
                            "plan_version": plan.version,
                            "step_id": step.step_id,
                            "plan_step_id": step.plan_step_id,
                            "step_title": step.title,
                            "artifact_ids": step.artifact_ids,
                            "result_summary": result.result_summary,
                        },
                    }
                )
            elif step.status == "failed":
                events.append(
                    {
                        "event_type": RunEventType.execution_step_failed.value,
                        "payload": {
                            "plan_id": plan.plan_id,
                            "plan_version": plan.version,
                            "step_id": step.step_id,
                            "plan_step_id": step.plan_step_id,
                            "step_title": step.title,
                            "failure_category": (
                                result.failure_category.value
                                if result.failure_category is not None
                                else ExecutionBridgeFailureCategory.runtime_failure.value
                            ),
                            "reason_summary": result.failure_summary,
                        },
                    }
                )
        return result.model_copy(update={"lifecycle_events": events})
