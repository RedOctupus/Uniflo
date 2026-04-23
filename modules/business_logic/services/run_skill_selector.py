from __future__ import annotations

from typing import Any, Iterable, Sequence

from modules.business_logic.models import (
    PlannerOutput,
    SkillSelectionInput,
    SkillSelectionOutcome,
)
from modules.business_logic.services.normalize import NormalizeService
from modules.business_logic.services.skill_router import SkillRouterService
from modules.data_ingest.public_api import list_skill_manifests
from shared.schemas.run import (
    PlanStep,
    SharedContext,
    SkillSelectionCandidateSummary,
    SkillSelectionFailureCategory,
)
from shared.schemas.skill_manifest import SkillManifest


class RunSkillSelectorService:
    """Select at most one reusable local skill from bounded run context."""

    MIN_MATCH_SCORE = 1.0
    AMBIGUITY_DELTA = 0.05
    MAX_CANDIDATE_SUMMARIES = 3

    @classmethod
    def build_selection_input(
        cls,
        *,
        run_goal: str | None,
        plan_summary: str | None,
        plan_steps: Sequence[PlanStep | str] | None,
        shared_context: SharedContext | None = None,
        normalized_semantics: dict[str, Any] | None = None,
    ) -> SkillSelectionInput:
        request_text = (run_goal or plan_summary or "").strip()
        semantics = normalized_semantics or NormalizeService.normalize_task_semantics(
            request_text
        )

        return SkillSelectionInput(
            goal=request_text,
            plan_summary=cls._clean_text(plan_summary),
            plan_steps=cls._normalize_plan_steps(plan_steps or []),
            normalized_goal=cls._clean_text(semantics.get("goal") or request_text),
            domain=(semantics.get("domain") or "general").strip() or "general",
            resource_needs=cls._normalize_list(semantics.get("resource_needs")),
            constraints=dict(semantics.get("constraints") or {}),
            missing_info=cls._normalize_list(semantics.get("missing_info")),
            shared_context_summary=cls._summarize_shared_context(shared_context),
        )

    @classmethod
    def select_for_run(
        cls,
        *,
        run_goal: str | None,
        plan_summary: str | None,
        plan_steps: Sequence[PlanStep | str] | None,
        shared_context: SharedContext | None = None,
        normalized_semantics: dict[str, Any] | None = None,
        manifests: list[SkillManifest] | None = None,
    ) -> SkillSelectionOutcome:
        selection_input = cls.build_selection_input(
            run_goal=run_goal,
            plan_summary=plan_summary,
            plan_steps=plan_steps,
            shared_context=shared_context,
            normalized_semantics=normalized_semantics,
        )
        return cls.select_for_input(selection_input, manifests=manifests)

    @classmethod
    def select_for_input(
        cls,
        selection_input: SkillSelectionInput,
        *,
        manifests: list[SkillManifest] | None = None,
    ) -> SkillSelectionOutcome:
        if cls._requires_more_context(selection_input):
            return SkillSelectionOutcome(
                selected=False,
                failure_category=SkillSelectionFailureCategory.unsupported_for_execution,
                reason_summary=(
                    "Current plan context is not suitable for one single executable skill."
                ),
            )

        available_manifests = manifests
        if available_manifests is None:
            available_manifests = list_skill_manifests(workflow_compatible=True)

        planner = PlannerOutput(
            goal=selection_input.normalized_goal or selection_input.goal,
            domain=selection_input.domain,
            resource_needs=selection_input.resource_needs,
            constraints=selection_input.constraints,
            missing_info=selection_input.missing_info,
        )
        routing = SkillRouterService.route(planner=planner, manifests=available_manifests)
        candidates = [
            candidate
            for candidate in routing.candidates
            if candidate.score >= cls.MIN_MATCH_SCORE
        ]

        if not candidates:
            return SkillSelectionOutcome(
                selected=False,
                failure_category=SkillSelectionFailureCategory.no_skill_match,
                reason_summary="No active local skill matched the current run context.",
            )

        executable = [candidate for candidate in candidates if candidate.executable]
        if not executable:
            return SkillSelectionOutcome(
                selected=False,
                failure_category=SkillSelectionFailureCategory.unsupported_for_execution,
                reason_summary=(
                    "Matched local skills are not executable for the current run."
                ),
                candidate_summaries=cls._build_candidate_summaries(candidates),
            )

        scoped_executable = [
            candidate
            for candidate in executable
            if cls._covers_requested_scope(selection_input, candidate)
        ]
        if not scoped_executable:
            return SkillSelectionOutcome(
                selected=False,
                failure_category=SkillSelectionFailureCategory.unsupported_for_execution,
                reason_summary=(
                    "No single executable local skill covers the current run needs."
                ),
                candidate_summaries=cls._build_candidate_summaries(executable),
            )

        top_candidate = scoped_executable[0]
        if len(scoped_executable) > 1 and cls._is_material_tie(
            scoped_executable[0], scoped_executable[1]
        ):
            return SkillSelectionOutcome(
                selected=False,
                failure_category=SkillSelectionFailureCategory.ambiguous_skill_match,
                reason_summary=(
                    "More than one executable local skill matched with similar confidence."
                ),
                candidate_summaries=cls._build_candidate_summaries(scoped_executable),
            )

        return SkillSelectionOutcome(
            selected=True,
            selected_skill_id=top_candidate.skill_id,
            reason_summary="Selected one active executable local skill for this run.",
            candidate_summaries=cls._build_candidate_summaries([top_candidate]),
        )

    @classmethod
    def _is_material_tie(cls, first: Any, second: Any) -> bool:
        if (first.score - second.score) > cls.AMBIGUITY_DELTA:
            return False
        return (
            getattr(first, "coverage_count", 0) == getattr(second, "coverage_count", 0)
            and bool(getattr(first, "capabilities_declared", False))
            == bool(getattr(second, "capabilities_declared", False))
            and str(getattr(first, "source_type", ""))
            == str(getattr(second, "source_type", ""))
        )

    @classmethod
    def _requires_more_context(
        cls, selection_input: SkillSelectionInput
    ) -> bool:
        return len(selection_input.missing_info) > 0

    @classmethod
    def _covers_requested_scope(
        cls,
        selection_input: SkillSelectionInput,
        candidate: Any,
    ) -> bool:
        requested = {need.lower() for need in selection_input.resource_needs if need}
        if not requested:
            return True
        supported = {
            need.lower()
            for need in getattr(candidate, "supported_needs", [])
            if need
        }
        return requested.issubset(supported)

    @classmethod
    def _build_candidate_summaries(
        cls, candidates: Sequence[Any]
    ) -> list[SkillSelectionCandidateSummary]:
        summaries: list[SkillSelectionCandidateSummary] = []
        for candidate in list(candidates)[: cls.MAX_CANDIDATE_SUMMARIES]:
            summaries.append(
                SkillSelectionCandidateSummary(
                    skill_id=candidate.skill_id,
                    score=round(float(candidate.score), 2),
                    executable=bool(candidate.executable),
                    reason_summary=cls._clean_text(getattr(candidate, "reason", None)),
                )
            )
        return summaries

    @classmethod
    def _normalize_plan_steps(
        cls, plan_steps: Sequence[PlanStep | str]
    ) -> list[str]:
        normalized: list[str] = []
        for step in plan_steps:
            if isinstance(step, PlanStep):
                parts = [step.title, step.description, step.expected_output]
                text = " ".join(part.strip() for part in parts if isinstance(part, str))
            else:
                text = str(step).strip()
            cleaned = cls._clean_text(text)
            if cleaned:
                normalized.append(cleaned)
        return normalized

    @classmethod
    def _summarize_shared_context(
        cls, shared_context: SharedContext | None
    ) -> dict[str, Any]:
        if shared_context is None:
            return {}
        summary: dict[str, Any] = {}
        if shared_context.goal:
            summary["goal"] = cls._clean_text(shared_context.goal)
        if shared_context.confirmed_facts:
            summary["confirmed_fact_keys"] = sorted(
                str(key) for key in shared_context.confirmed_facts.keys()
            )[:5]
        if shared_context.used_skills:
            summary["used_skills"] = cls._normalize_list(shared_context.used_skills)[:3]
        if shared_context.used_tools:
            summary["used_tools"] = cls._normalize_list(shared_context.used_tools)[:3]
        if shared_context.data_ingest_sources:
            summary["data_ingest_sources"] = cls._normalize_list(
                shared_context.data_ingest_sources
            )[:3]
        return summary

    @staticmethod
    def _normalize_list(values: Iterable[Any] | None) -> list[str]:
        normalized: list[str] = []
        for value in values or []:
            text = str(value).strip()
            if text and text not in normalized:
                normalized.append(text)
        return normalized

    @staticmethod
    def _clean_text(value: str | None) -> str | None:
        if value is None:
            return None
        collapsed = " ".join(value.replace("\n", " ").split())
        if not collapsed:
            return None
        return collapsed[:160]
