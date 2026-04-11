from __future__ import annotations

from modules.business_logic.models import (
    ExecutionResult,
    PlannerOutput,
    SkillRoutingDecision,
    SynthesizerOutput,
)


class SynthesizerService:
    """Minimal synthesizer role: completion/follow-up/degrade decision in one place."""

    @staticmethod
    def synthesize(
        *,
        request: str,
        planner: PlannerOutput,
        skill_routing: SkillRoutingDecision,
        execution_results: list[ExecutionResult],
    ) -> SynthesizerOutput:
        if planner.missing_info:
            questions = [f"请补充{item}信息。" for item in planner.missing_info]
            return SynthesizerOutput(
                done=False,
                final_answer="当前信息不足，无法完成检索与汇总。",
                follow_up_questions=questions,
                next_action="follow_up",
            )

        if not execution_results:
            return SynthesizerOutput(
                done=False,
                final_answer="当前没有可执行结果，请稍后重试。",
                follow_up_questions=[],
                next_action="degrade",
            )

        successful = [item for item in execution_results if item.success]
        if successful:
            summaries = "；".join(item.summary for item in successful)
            return SynthesizerOutput(
                done=True,
                final_answer=f"已完成请求“{request}”的处理。{summaries}",
                follow_up_questions=[],
                next_action="complete",
            )

        primary_error = execution_results[0]
        fallback_hint = ""
        if skill_routing.candidates:
            fallback_hint = f"候选技能数：{len(skill_routing.candidates)}。"

        return SynthesizerOutput(
            done=False,
            final_answer=(
                "执行阶段失败，已记录错误并建议降级处理。"
                f"错误码：{primary_error.error_code or 'UNKNOWN'}。{fallback_hint}"
            ),
            follow_up_questions=[],
            next_action="degrade",
        )
