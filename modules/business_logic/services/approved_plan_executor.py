from __future__ import annotations

import asyncio
import re
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Awaitable, Callable, Optional

from pydantic import BaseModel, Field

from modules.business_logic.models import ExecutionResult, SkillCandidate
from modules.business_logic.services.executor import ExecutorService
from modules.data_ingest.core.models import DataResult
from shared.schemas.run import (
    ArtifactRef,
    ArtifactType,
    AuditRelationRef,
    AuditRelationType,
    ExecutionBridgeFailureCategory,
    Plan,
    PlanStatus,
    Run,
    Shareability,
)

ApprovedPlanCandidateExecutor = Callable[
    ..., Awaitable[tuple[ExecutionResult, DataResult | None]]
]


class ExecutionProgressRecord(BaseModel):
    step_id: str
    plan_step_id: Optional[str] = None
    title: str
    status: str
    summary: Optional[str] = None
    artifact_ids: list[str] = Field(default_factory=list)


class ApprovedPlanExecutionTranslation(BaseModel):
    skill_candidate: SkillCandidate
    task_id: str
    request: str
    step_id: str
    plan_step_id: str
    step_title: str


class ApprovedPlanExecutionResult(BaseModel):
    started: bool = False
    completed: bool = False
    failure_category: Optional[ExecutionBridgeFailureCategory] = None
    failure_summary: Optional[str] = None
    step_results: list[ExecutionProgressRecord] = Field(default_factory=list)
    artifact_refs: list[ArtifactRef] = Field(default_factory=list)
    relation_refs: list[AuditRelationRef] = Field(default_factory=list)
    lifecycle_events: list[dict[str, Any]] = Field(default_factory=list)
    result_summary: Optional[dict[str, Any]] = None


class ApprovedPlanExecutor:
    """Translate one approved plan into the existing skill execution entry."""

    def __init__(
        self,
        *,
        executor_service: Optional[ExecutorService] = None,
        candidate_executor: Optional[ApprovedPlanCandidateExecutor] = None,
    ) -> None:
        self._executor_service = executor_service
        self._candidate_executor = candidate_executor

    def is_available(self) -> bool:
        return self._candidate_executor is not None or self._executor_service is not None

    def translate(self, *, run: Run, plan: Plan) -> ApprovedPlanExecutionTranslation:
        self._validate_supported(run=run, plan=plan)
        step = plan.steps[0]
        skill_id = self._resolve_skill_id(run)
        request = self._build_request(run=run, plan=plan, step_title=step.title)
        return ApprovedPlanExecutionTranslation(
            skill_candidate=SkillCandidate(
                skill_id=skill_id,
                score=1.0,
                reason="Approved plan execution bridge",
                executable=True,
            ),
            task_id=run.run_id,
            request=request,
            step_id=f"exec_{step.step_id}",
            plan_step_id=step.step_id,
            step_title=step.title,
        )

    def execute(self, *, run: Run, plan: Plan) -> ApprovedPlanExecutionResult:
        if not self.is_available():
            return ApprovedPlanExecutionResult(
                failure_category=ExecutionBridgeFailureCategory.bridge_unavailable,
                failure_summary="Approved plan execution bridge is unavailable.",
            )
        try:
            translation = self.translate(run=run, plan=plan)
        except ValueError as exc:
            return ApprovedPlanExecutionResult(
                failure_category=ExecutionBridgeFailureCategory.unsupported_plan,
                failure_summary=self._safe_summary(str(exc)),
            )

        try:
            execution_result, data_result = self._run_translation_sync(translation)
        except Exception:
            return self._runtime_failure_result(translation)

        if not execution_result.success:
            return self._runtime_failure_result(
                translation,
                execution_result.summary,
            )

        artifact_refs, relation_refs = self._build_success_refs(
            run=run, translation=translation
        )

        return ApprovedPlanExecutionResult(
            started=True,
            completed=True,
            step_results=[
                ExecutionProgressRecord(
                    step_id=translation.step_id,
                    plan_step_id=translation.plan_step_id,
                    title=translation.step_title,
                    status="completed",
                    summary="Approved plan executed through existing skill path.",
                    artifact_ids=[artifact_refs[0].artifact_id] if artifact_refs else [],
                )
            ],
            artifact_refs=artifact_refs,
            relation_refs=relation_refs,
            result_summary=self._build_result_summary(
                translation=translation,
                data_result=data_result,
            ),
        )

    async def _execute_translation(
        self, translation: ApprovedPlanExecutionTranslation
    ) -> tuple[ExecutionResult, DataResult | None]:
        if self._candidate_executor is not None:
            return await self._candidate_executor(
                skill_candidate=translation.skill_candidate,
                task_id=translation.task_id,
                request=translation.request,
            )
        assert self._executor_service is not None
        return await self._executor_service.execute_skill_candidate(
            skill_candidate=translation.skill_candidate,
            task_id=translation.task_id,
            request=translation.request,
        )

    def _run_translation_sync(
        self, translation: ApprovedPlanExecutionTranslation
    ) -> tuple[ExecutionResult, DataResult | None]:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        if loop is not None and loop.is_running():
            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(
                    lambda: asyncio.run(self._execute_translation(translation))
                )
                return future.result()
        return asyncio.run(self._execute_translation(translation))

    @staticmethod
    def _validate_supported(*, run: Run, plan: Plan) -> None:
        if plan.status != PlanStatus.approved:
            raise ValueError("Plan must be approved before execution.")
        if plan.run_id != run.run_id:
            raise ValueError("Approved plan does not belong to run.")
        if not plan.steps:
            raise ValueError("Approved plan must contain at least one step.")
        if not (run.goal or "").strip():
            raise ValueError("Approved run goal is required for execution.")

    @staticmethod
    def _build_request(*, run: Run, plan: Plan, step_title: str) -> str:
        return "\n".join(
            [
                (run.goal or "").strip(),
                f"Plan summary: {plan.summary}",
                f"Approved step: {step_title}",
            ]
        ).strip()

    @staticmethod
    def _resolve_skill_id(run: Run) -> str:
        # `004` keeps the persisted run binding as the authoritative bridge input.
        if run.second_level_skill_id:
            return run.second_level_skill_id
        if len(run.shared_context.used_skills) == 1:
            return run.shared_context.used_skills[0]
        raise ValueError("Approved plan cannot be mapped to a single reusable skill.")

    def _runtime_failure_result(
        self,
        translation: ApprovedPlanExecutionTranslation,
        summary: Optional[str] = None,
    ) -> ApprovedPlanExecutionResult:
        return ApprovedPlanExecutionResult(
            started=True,
            completed=False,
            failure_category=ExecutionBridgeFailureCategory.runtime_failure,
            failure_summary=self._safe_summary(
                summary or "Approved plan execution failed safely."
            ),
            step_results=[
                ExecutionProgressRecord(
                    step_id=translation.step_id,
                    plan_step_id=translation.plan_step_id,
                    title=translation.step_title,
                    status="failed",
                    summary="Approved plan execution failed safely.",
                )
            ],
        )

    @staticmethod
    def _build_success_refs(
        *,
        run: Run,
        translation: ApprovedPlanExecutionTranslation,
    ) -> tuple[list[ArtifactRef], list[AuditRelationRef]]:
        artifact_id = f"art_{uuid.uuid4().hex[:12]}"
        relation_artifact_id = f"rel_{uuid.uuid4().hex[:12]}"
        relation_skill_id = f"rel_{uuid.uuid4().hex[:12]}"
        artifact = ArtifactRef(
            artifact_id=artifact_id,
            run_id=run.run_id,
            artifact_type=ArtifactType.result,
            title=f"Result summary for {translation.step_title}",
            content_ref=f"artifact://{run.run_id}/result/{artifact_id}",
            shareability=Shareability.shareable_summary,
        )
        produced_artifact = AuditRelationRef(
            relation_id=relation_artifact_id,
            run_id=run.run_id,
            from_type="run",
            from_id=run.run_id,
            to_type="artifact",
            to_id=artifact_id,
            relation_type=AuditRelationType.produced_artifact,
        )
        uses_skill = AuditRelationRef(
            relation_id=relation_skill_id,
            run_id=run.run_id,
            from_type="run",
            from_id=run.run_id,
            to_type="skill",
            to_id=translation.skill_candidate.skill_id,
            relation_type=AuditRelationType.uses_skill,
        )
        return [artifact], [produced_artifact, uses_skill]

    @staticmethod
    def _build_result_summary(
        *,
        translation: ApprovedPlanExecutionTranslation,
        data_result: DataResult | None,
    ) -> dict[str, Any]:
        if data_result is None:
            return {"skill_id": translation.skill_candidate.skill_id}
        return {
            "skill_id": translation.skill_candidate.skill_id,
            "record_count": data_result.total,
            "platform": data_result.platform.value,
            "category": data_result.category.value,
        }

    @staticmethod
    def _safe_summary(value: str) -> str:
        normalized = " ".join(value.strip().split())
        normalized = re.sub(r"/Users/[^\s\"']+", "[redacted_path]", normalized)
        normalized = re.sub(r"sk-[A-Za-z0-9_-]{8,}", "[redacted_token]", normalized)
        normalized = re.sub(
            r"(?i)(api[_-]?key|token|secret)[=:][^\s\"']+",
            r"\1=[redacted]",
            normalized,
        )
        normalized = normalized.replace("Traceback", "redacted_failure")
        return normalized[:240] if normalized else "Approved plan is unsupported."
