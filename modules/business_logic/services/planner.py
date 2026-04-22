from __future__ import annotations

import uuid

from modules.business_logic.models import PlannerOutput
from modules.business_logic.services.normalize import NormalizeService
from modules.business_logic.services.planner_llm import (
    PlannerLLMClient,
    build_planner_input,
    candidate_to_plan,
    extract_plan_candidate,
    summarize_plan_for_replan,
)
from shared.schemas.run import (
    Plan,
    PlanStatus,
    PlanStep,
    PlanStepStatus,
    PlannerFallbackReason,
    PlannerMode,
)


class PlannerService:
    """Minimal planner role: normalize request into structured planning output."""

    INITIAL_PLAN_TIMEOUT_SECONDS = 60
    REPLAN_TIMEOUT_SECONDS = 45

    @staticmethod
    def plan(user_request: str) -> PlannerOutput:
        semantics = NormalizeService.normalize_task_semantics(user_request)
        return PlannerOutput(**semantics)

    @staticmethod
    def build_minimum_plan(
        run_id: str,
        user_request: str,
        *,
        version: int = 1,
        planner_fallback_reason: PlannerFallbackReason | None = None,
    ) -> Plan:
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
            version=version,
            status=PlanStatus.awaiting_confirmation,
            summary=f"Plan for: {output.goal}",
            steps=steps,
            risks=risks,
            confirmation_required=True,
            planner_mode=PlannerMode.rule_fallback,
            planner_fallback_reason=planner_fallback_reason,
        )

    @staticmethod
    def build_plan(
        run_id: str,
        user_request: str,
        *,
        version: int = 1,
        mode: str = "initial_plan",
        replan_reason: str | None = None,
        previous_plan: Plan | None = None,
        llm_client: PlannerLLMClient | None = None,
    ) -> Plan:
        semantics = PlannerService.plan(user_request)
        planner_input = build_planner_input(
            user_request,
            semantics,
            version=version,
            mode=mode,
            replan_reason_summary=replan_reason,
            previous_plan_id=previous_plan.plan_id if previous_plan else None,
            previous_plan_version=previous_plan.version if previous_plan else None,
            previous_plan_summary=(
                summarize_plan_for_replan(previous_plan) if previous_plan else None
            ),
        )
        client = llm_client or PlannerLLMClient(
            request_timeout_seconds=(
                PlannerService.REPLAN_TIMEOUT_SECONDS
                if mode == "replan"
                else PlannerService.INITIAL_PLAN_TIMEOUT_SECONDS
            )
        )

        try:
            raw_text = client.generate_plan_text(planner_input)
            candidate = extract_plan_candidate(raw_text)
            return candidate_to_plan(run_id, version, candidate)
        except Exception as exc:
            fallback_reason = getattr(
                exc,
                "reason",
                PlannerFallbackReason.model_error,
            )
            if not isinstance(fallback_reason, PlannerFallbackReason):
                fallback_reason = PlannerFallbackReason.model_error
            return PlannerService.build_minimum_plan(
                run_id,
                user_request,
                version=version,
                planner_fallback_reason=fallback_reason,
            )
