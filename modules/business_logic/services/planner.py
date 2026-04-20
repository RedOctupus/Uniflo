from __future__ import annotations

import uuid

from modules.business_logic.models import PlannerOutput
from modules.business_logic.services.normalize import NormalizeService
from shared.schemas.run import Plan, PlanStatus, PlanStep, PlanStepStatus


class PlannerService:
    """Minimal planner role: normalize request into structured planning output."""

    @staticmethod
    def plan(user_request: str) -> PlannerOutput:
        semantics = NormalizeService.normalize_task_semantics(user_request)
        return PlannerOutput(**semantics)

    @staticmethod
    def build_minimum_plan(run_id: str, user_request: str) -> Plan:
        output = PlannerService.plan(user_request)
        risks = []
        if output.missing_info:
            risks.append(
                "Missing information detected: " + ", ".join(output.missing_info)
            )

        steps = [
            PlanStep(
                step_id="step_1",
                title="Understand request",
                description=f"Normalize the task intent for domain: {output.domain}",
                status=PlanStepStatus.pending,
                assigned_role="planner",
                expected_output="Structured task understanding",
            ),
            PlanStep(
                step_id="step_2",
                title="Prepare backend execution path",
                description="Keep this MVP at the plan-confirmation boundary.",
                depends_on=["step_1"],
                status=PlanStepStatus.pending,
                assigned_role="coordinator",
                expected_output="Backend-verifiable run and plan state",
            ),
        ]
        if output.resource_needs:
            steps.append(
                PlanStep(
                    step_id="step_3",
                    title="Identify required resources",
                    description="Record resource needs without starting skill execution.",
                    depends_on=["step_2"],
                    status=PlanStepStatus.pending,
                    assigned_role="planner",
                    expected_output=", ".join(output.resource_needs),
                )
            )

        return Plan(
            plan_id=f"plan_{uuid.uuid4().hex}",
            run_id=run_id,
            version=1,
            status=PlanStatus.awaiting_confirmation,
            summary=f"Plan for: {output.goal}",
            steps=steps,
            risks=risks,
            confirmation_required=True,
        )
