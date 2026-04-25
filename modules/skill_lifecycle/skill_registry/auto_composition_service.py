from __future__ import annotations

import inspect
import json
import re
from typing import Any, Callable

from pydantic import ValidationError

from modules.orchestration.skill_runtime.llm_agent_policy import policy_service
from shared.config.backend_config import config
from shared.schemas.llm_agent_policy import PolicyContext, PolicyRisk, PolicyTask
from shared.schemas.personal_space import (
    PersonalAssetFailure,
    PersonalAssetResult,
    SavePersonalAssetRequest,
)
from shared.schemas.second_level_auto_composition import (
    SecondLevelAutoCompositionFailure,
    SecondLevelAutoCompositionFailureStage,
    SecondLevelAutoCompositionRequest,
    SecondLevelAutoCompositionResult,
    SecondLevelAutoCompositionStage,
    SecondLevelAutoCompositionStatus,
    SecondLevelCompositionExplanationStatus,
    SecondLevelCompositionExplanationStep,
    SecondLevelCompositionPlan,
    SecondLevelSaveDecision,
    SecondLevelSaveDecisionStatus,
)
from shared.schemas.second_level_skill import (
    SecondLevelExecutionPolicy,
    SecondLevelExecutionPolicyMode,
    SecondLevelSkillAssemblyRequest,
    SecondLevelSkillAssemblyResult,
    SecondLevelSkillDefinition,
    SecondLevelSkillExecutionRequest,
    SecondLevelSkillExecutionResult,
    SecondLevelSkillFailure,
)
from shared.schemas.skill_acquisition import (
    SkillAcquisitionRequest,
    SkillAcquisitionResult,
    SkillAcquisitionStatus,
)


class SecondLevelAutoCompositionPlanner:
    async def plan(
        self, request: SecondLevelAutoCompositionRequest
    ) -> SecondLevelCompositionPlan:
        llm_config = config.llm.get("default")
        if (
            not llm_config
            or not llm_config.model
            or not llm_config.base_url
            or (
                not llm_config.api_key
                and llm_config.api_type != "aws"
                and not llm_config.base_url.startswith(("http://127.0.0.1", "http://localhost"))
            )
        ):
            raise RuntimeError("LLM configuration is unavailable")

        from modules.orchestration.runtime.llm_impl import LLM

        prompt = (
            "Create a bounded P2-5 second-level skill composition plan. "
            "Return JSON only with keys: name, description, user_goal, intent, "
            "rationale, first_level_needs, input_contract, output_contract, "
            "execution_policy. first_level_needs items must include query, "
            "optional platform/category, reason, optional verification_inputs. "
            "Do not include memory, scheduler, market, identity, or remote "
            "second-level retrieval work. Maximum first-level needs: "
            f"{request.max_first_level_skills}.\nNeed: {request.user_need}"
        )
        raw = await LLM().ask(
            [{"role": "user", "content": prompt}],
            stream=False,
            temperature=0,
        )
        data = self._json_object(raw)
        if not data:
            raise ValueError("LLM did not return a JSON object")
        data = self._normalize_llm_plan_data(data)
        plan = SecondLevelCompositionPlan.model_validate(data)
        if len(plan.first_level_needs) > request.max_first_level_skills:
            raise ValueError("LLM plan exceeded max_first_level_skills")
        return plan

    @staticmethod
    def _normalize_llm_plan_data(data: dict[str, Any]) -> dict[str, Any]:
        first_level_needs = data.get("first_level_needs")
        execution_policy = data.get("execution_policy")
        if isinstance(first_level_needs, list) and isinstance(execution_policy, dict):
            expected_count_raw = execution_policy.get("expected_first_level_skill_count")
            try:
                expected_count = (
                    int(expected_count_raw)
                    if expected_count_raw is not None
                    else None
                )
            except (TypeError, ValueError):
                expected_count = None
            mode = execution_policy.get("mode")
            if (
                expected_count is None
                or expected_count != len(first_level_needs)
                or (
                    mode == "single_first_level_skill"
                    and len(first_level_needs) != 1
                )
                or (
                    mode == "explicit_sequential_first_level_skills"
                    and len(first_level_needs) < 2
                )
            ):
                data.pop("execution_policy", None)
        return data

    @staticmethod
    def _json_object(raw: str) -> dict[str, Any]:
        text = (raw or "").strip()
        match = re.search(r"\{.*\}", text, flags=re.S)
        if match:
            text = match.group(0)
        try:
            parsed = json.loads(text)
        except Exception:
            return {}
        return parsed if isinstance(parsed, dict) else {}


class SecondLevelAutoCompositionService:
    def __init__(
        self,
        *,
        planner: SecondLevelAutoCompositionPlanner | None = None,
        acquire_first_level_skill: Callable[..., Any] | None = None,
        assemble_second_level_skill: Callable[..., Any] | None = None,
        execute_second_level_skill: Callable[..., Any] | None = None,
        save_second_level_skill_asset: Callable[..., Any] | None = None,
    ) -> None:
        self.planner = planner or SecondLevelAutoCompositionPlanner()
        self.acquire_first_level_skill = (
            acquire_first_level_skill or self._default_acquire_first_level_skill
        )
        self.assemble_second_level_skill = (
            assemble_second_level_skill or self._default_assemble_second_level_skill
        )
        self.execute_second_level_skill = (
            execute_second_level_skill or self._default_execute_second_level_skill
        )
        self.save_second_level_skill_asset = (
            save_second_level_skill_asset or self._default_save_second_level_skill_asset
        )

    async def auto_compose(
        self, request: SecondLevelAutoCompositionRequest | dict[str, Any]
    ) -> SecondLevelAutoCompositionResult | SecondLevelAutoCompositionFailure:
        explanation: list[SecondLevelCompositionExplanationStep] = []
        try:
            payload = (
                request
                if isinstance(request, SecondLevelAutoCompositionRequest)
                else SecondLevelAutoCompositionRequest(**request)
            )
        except (ValidationError, ValueError) as exc:
            return self._failure(
                stage=SecondLevelAutoCompositionFailureStage.CONTRACT_VALIDATION_FAILED,
                error_code="INVALID_AUTO_COMPOSITION_REQUEST",
                message="Second-level auto-composition request is invalid.",
                details={"reason": self._safe_error(exc)},
                explanation=explanation,
                recoverable=True,
            )

        continuation = payload.continuation or {}
        start_index = 0
        if continuation:
            try:
                plan = SecondLevelCompositionPlan.model_validate(continuation.get("plan") or {})
                acquisition_results = [
                    SkillAcquisitionResult.model_validate(item)
                    for item in continuation.get("acquisition_results") or []
                ]
                start_index = int(continuation.get("current_need_index") or len(acquisition_results))
                explanation.append(
                    self._step(
                        SecondLevelAutoCompositionStage.PLANNING,
                        SecondLevelCompositionExplanationStatus.COMPLETED,
                        "Resumed bounded second-level composition plan from pending confirmation.",
                        {
                            "first_level_need_count": len(plan.first_level_needs),
                            "resume_index": start_index,
                        },
                    )
                )
            except Exception as exc:
                return self._failure(
                    stage=SecondLevelAutoCompositionFailureStage.CONTINUATION_INVALID,
                    error_code="AUTO_COMPOSE_CONTINUATION_INVALID",
                    message="Auto-composition continuation state is invalid.",
                    details={"reason": self._safe_error(exc)},
                    explanation=explanation,
                    recoverable=True,
                )
        else:
            acquisition_results = []
            try:
                plan = await self.planner.plan(payload)
                explanation.append(
                    self._step(
                        SecondLevelAutoCompositionStage.PLANNING,
                        SecondLevelCompositionExplanationStatus.COMPLETED,
                        "Created bounded second-level composition plan.",
                        {
                            "first_level_need_count": len(plan.first_level_needs),
                            "rationale": self._bounded(plan.rationale),
                        },
                    )
                )
            except RuntimeError as exc:
                explanation.append(
                    self._step(
                        SecondLevelAutoCompositionStage.PLANNING,
                        SecondLevelCompositionExplanationStatus.FAILED,
                        "LLM planning is unavailable.",
                    )
                )
                return self._failure(
                    stage=SecondLevelAutoCompositionFailureStage.LLM_UNAVAILABLE,
                    error_code="LLM_UNAVAILABLE",
                    message="LLM planning is unavailable for second-level auto-composition.",
                    details={"reason": self._safe_error(exc)},
                    explanation=explanation,
                    recoverable=True,
                )
            except Exception as exc:
                explanation.append(
                    self._step(
                        SecondLevelAutoCompositionStage.PLANNING,
                        SecondLevelCompositionExplanationStatus.FAILED,
                        "Failed to create a valid second-level composition plan.",
                    )
                )
                return self._failure(
                    stage=SecondLevelAutoCompositionFailureStage.PLANNING_FAILED,
                    error_code="PLANNING_FAILED",
                    message="Failed to create a valid second-level composition plan.",
                    details={"reason": self._safe_error(exc)},
                    explanation=explanation,
                    recoverable=True,
                )

        for index, need in enumerate(plan.first_level_needs[start_index:], start=start_index):
            if continuation and index == start_index and continuation.get("pending_acquisition_request"):
                acquisition_request = SkillAcquisitionRequest(
                    **dict(continuation.get("pending_acquisition_request") or {})
                )
            else:
                fallback_verification_inputs = need.verification_inputs or payload.validation_inputs
                mapped = await policy_service.normalize_arguments(
                    PolicyContext(
                        policy_task=PolicyTask.SKILL_INPUTS,
                        user_text=need.query,
                        original_user_input=payload.user_need,
                        known_inputs=dict(fallback_verification_inputs or {}),
                        required_inputs=["query"],
                        skill_context=need.model_dump(mode="json"),
                        tool_context={
                            "tool_name": "auto_compose_verification_inputs",
                            "allowed_fields": list(
                                dict.fromkeys(
                                    [
                                        "query",
                                        "city",
                                        "location",
                                        "destination",
                                        "date_range",
                                        "travelers",
                                        *dict(fallback_verification_inputs or {}).keys(),
                                    ]
                                )
                            ),
                        },
                        risk_level=PolicyRisk.MEDIUM,
                    ),
                    fallback_inputs={
                        "query": need.query,
                        **dict(fallback_verification_inputs or {}),
                    },
                )
                acquisition_request = SkillAcquisitionRequest(
                    query=need.query,
                    platform=need.platform,
                    category=need.category,
                    allow_local_search=payload.allow_local_search,
                    allow_remote_search=payload.allow_remote_search,
                    allow_create_fallback=payload.allow_create_fallback,
                    remote_sources=payload.remote_sources,
                    remote_source_ref=payload.remote_source_ref,
                    verification_inputs=mapped.normalized_inputs
                    or fallback_verification_inputs,
                )
            try:
                result = await self._maybe_await(
                    self.acquire_first_level_skill(acquisition_request)
                )
            except Exception as exc:
                explanation.append(
                    self._step(
                        SecondLevelAutoCompositionStage.FIRST_LEVEL_ACQUISITION,
                        SecondLevelCompositionExplanationStatus.FAILED,
                        "First-level acquisition raised a bounded failure.",
                        {"query": need.query},
                    )
                )
                return self._failure(
                    stage=SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_FAILED,
                    error_code="FIRST_LEVEL_ACQUISITION_EXCEPTION",
                    message="First-level skill acquisition failed.",
                    details={"reason": self._safe_error(exc), "query": need.query},
                    plan=plan,
                    acquisition_results=acquisition_results,
                    explanation=explanation,
                    recoverable=True,
                )

            acquisition_results.append(result)
            explanation.append(
                self._step(
                    SecondLevelAutoCompositionStage.FIRST_LEVEL_ACQUISITION,
                    self._acquisition_explanation_status(result),
                    "Processed first-level acquisition result.",
                    {
                        "query": need.query,
                        "status": result.status.value,
                        "skill_id": result.skill_id,
                        "source_type": result.source_type.value if result.source_type else "",
                        "source_ref": result.source_ref,
                        "reason": self._bounded(need.reason),
                    },
                )
            )

            if result.status in {
                SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED,
                SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED,
            }:
                continuation_state = {
                    "request": payload.model_dump(mode="json", exclude={"continuation"}),
                    "plan": plan.model_dump(mode="json"),
                    "acquisition_results": [
                        item.model_dump(mode="json") for item in acquisition_results[:-1]
                    ],
                    "current_need_index": index,
                    "pending_acquisition_request": acquisition_request.model_dump(mode="json"),
                    "pending_acquisition_status": result.status.value,
                    "pending_acquisition_result": result.model_dump(mode="json"),
                }
                return self._failure(
                    stage=SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_PENDING,
                    error_code="FIRST_LEVEL_ACQUISITION_PENDING_CONFIRMATION",
                    message="First-level acquisition requires confirmation before composition can continue.",
                    details={
                        "status": result.status.value,
                        "query": need.query,
                        "continuation": continuation_state,
                    },
                    plan=plan,
                    acquisition_results=acquisition_results,
                    explanation=explanation,
                    recoverable=True,
                )
            if result.status not in {
                SkillAcquisitionStatus.LOCAL_HIT,
                SkillAcquisitionStatus.REMOTE_INSTALL,
                SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK,
            }:
                return self._failure(
                    stage=SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_FAILED,
                    error_code="FIRST_LEVEL_ACQUISITION_FAILED",
                    message="First-level acquisition did not produce a runnable skill.",
                    details={
                        "status": result.status.value,
                        "failure": self._bounded(result.failure),
                        "error_code": result.error_code,
                        "remote_install_evidence": result.remote_install_evidence,
                        "usability_verification": result.usability_verification.model_dump(mode="json")
                        if result.usability_verification
                        else {},
                        "query": need.query,
                    },
                    plan=plan,
                    acquisition_results=acquisition_results,
                    explanation=explanation,
                    recoverable=True,
                )

        assembly_result = await self._assemble(payload, plan, acquisition_results, explanation)
        if isinstance(assembly_result, SecondLevelAutoCompositionFailure):
            return assembly_result
        definition = assembly_result.definition

        validation = await self._validate_execution(payload, definition, plan, acquisition_results, explanation)
        if isinstance(validation, SecondLevelAutoCompositionFailure):
            return validation

        if not payload.auto_save:
            save_decision = SecondLevelSaveDecision(
                status=SecondLevelSaveDecisionStatus.NOT_REQUESTED,
                should_save=False,
                reason="auto_save=false; generated second-level skill was not saved to personal space.",
            )
            explanation.append(
                self._step(
                    SecondLevelAutoCompositionStage.SAVE,
                    SecondLevelCompositionExplanationStatus.SKIPPED,
                    save_decision.reason,
                    {"second_level_skill_id": definition.second_level_skill_id},
                )
            )
            return SecondLevelAutoCompositionResult(
                status=SecondLevelAutoCompositionStatus.VALIDATED_NOT_SAVED,
                plan=plan,
                acquisition_results=acquisition_results,
                definition=definition,
                validation=validation,
                save_decision=save_decision,
                explanation=explanation,
            )

        save_result = await self._save(payload, definition, validation.run_id, plan, acquisition_results, validation, explanation)
        if isinstance(save_result, SecondLevelAutoCompositionFailure):
            return save_result

        return SecondLevelAutoCompositionResult(
            status=SecondLevelAutoCompositionStatus.COMPLETED,
            plan=plan,
            acquisition_results=acquisition_results,
            definition=definition,
            validation=validation,
            save_decision=SecondLevelSaveDecision(
                status=SecondLevelSaveDecisionStatus.SAVED,
                should_save=True,
                asset_id=save_result.asset.asset_id,
                reason="Execution validation succeeded and the second-level skill was saved to personal space.",
            ),
            personal_asset=save_result.asset,
            explanation=explanation,
        )

    async def _assemble(
        self,
        payload: SecondLevelAutoCompositionRequest,
        plan: SecondLevelCompositionPlan,
        acquisition_results: list[SkillAcquisitionResult],
        explanation: list[SecondLevelCompositionExplanationStep],
    ) -> SecondLevelSkillAssemblyResult | SecondLevelAutoCompositionFailure:
        try:
            result = await self._maybe_await(
                self.assemble_second_level_skill(
                    SecondLevelSkillAssemblyRequest(
                        name=plan.name,
                        description=plan.description or payload.description or plan.user_goal,
                        user_goal=plan.user_goal,
                        intent=plan.intent,
                        acquisition_results=acquisition_results,
                        input_contract=plan.input_contract,
                        output_contract=plan.output_contract,
                        execution_policy=self._execution_policy_for_acquisitions(
                            plan, acquisition_results
                        ),
                        created_by="p2_5_auto_composition",
                        source_run_id=payload.source_run_id,
                    )
                )
            )
        except Exception as exc:
            result = SecondLevelSkillFailure(
                stage="persistence_failed",
                error_code="SECOND_LEVEL_ASSEMBLY_EXCEPTION",
                message="Second-level assembly raised an exception.",
                details={"reason": self._safe_error(exc)},
                recoverable=True,
            )

        if isinstance(result, SecondLevelSkillFailure):
            explanation.append(
                self._step(
                    SecondLevelAutoCompositionStage.ASSEMBLY,
                    SecondLevelCompositionExplanationStatus.FAILED,
                    "Second-level definition assembly failed.",
                    {"error_code": result.error_code},
                )
            )
            return self._failure(
                stage=SecondLevelAutoCompositionFailureStage.DEFINITION_INVALID,
                error_code=result.error_code or "SECOND_LEVEL_DEFINITION_INVALID",
                message=result.message or "Second-level definition assembly failed.",
                details=result.details,
                plan=plan,
                acquisition_results=acquisition_results,
                explanation=explanation,
                recoverable=result.recoverable,
            )

        explanation.append(
            self._step(
                SecondLevelAutoCompositionStage.ASSEMBLY,
                SecondLevelCompositionExplanationStatus.COMPLETED,
                "Assembled formal second-level skill definition.",
                {"second_level_skill_id": result.definition.second_level_skill_id},
            )
        )
        return result

    @staticmethod
    def _execution_policy_for_acquisitions(
        plan: SecondLevelCompositionPlan,
        acquisition_results: list[SkillAcquisitionResult],
    ) -> SecondLevelExecutionPolicy:
        unique_skill_ids: list[str] = []
        for result in acquisition_results:
            if result.status not in {
                SkillAcquisitionStatus.LOCAL_HIT,
                SkillAcquisitionStatus.REMOTE_INSTALL,
                SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK,
            }:
                continue
            if result.skill_id and result.skill_id not in unique_skill_ids:
                unique_skill_ids.append(result.skill_id)
        unique_count = len(unique_skill_ids)
        if unique_count == plan.execution_policy.expected_first_level_skill_count:
            return plan.execution_policy
        mode = (
            SecondLevelExecutionPolicyMode.SINGLE_FIRST_LEVEL_SKILL
            if unique_count <= 1
            else SecondLevelExecutionPolicyMode.EXPLICIT_SEQUENTIAL_FIRST_LEVEL_SKILLS
        )
        return SecondLevelExecutionPolicy(
            mode=mode,
            expected_first_level_skill_count=max(unique_count, 1),
        )

    async def _validate_execution(
        self,
        payload: SecondLevelAutoCompositionRequest,
        definition: SecondLevelSkillDefinition,
        plan: SecondLevelCompositionPlan,
        acquisition_results: list[SkillAcquisitionResult],
        explanation: list[SecondLevelCompositionExplanationStep],
    ) -> SecondLevelSkillExecutionResult | SecondLevelAutoCompositionFailure:
        try:
            result = await self._maybe_await(
                self.execute_second_level_skill(
                    SecondLevelSkillExecutionRequest(
                        second_level_skill_id=definition.second_level_skill_id,
                        inputs=payload.validation_inputs,
                        user_id=payload.user_id,
                        source_run_id=payload.source_run_id,
                    )
                )
            )
        except Exception as exc:
            result = SecondLevelSkillFailure(
                stage="execution_failed",
                error_code="SECOND_LEVEL_EXECUTION_EXCEPTION",
                message="Second-level execution validation raised an exception.",
                details={"reason": self._safe_error(exc)},
                recoverable=True,
            )

        if isinstance(result, SecondLevelSkillFailure):
            save_decision = SecondLevelSaveDecision(
                status=SecondLevelSaveDecisionStatus.SKIPPED_DUE_TO_VALIDATION_FAILURE,
                should_save=False,
                reason="Execution validation failed; personal-space save was skipped.",
            )
            explanation.append(
                self._step(
                    SecondLevelAutoCompositionStage.EXECUTION_VALIDATION,
                    SecondLevelCompositionExplanationStatus.FAILED,
                    "Execution validation failed.",
                    {"error_code": result.error_code},
                )
            )
            return self._failure(
                stage=SecondLevelAutoCompositionFailureStage.EXECUTION_VALIDATION_FAILED,
                error_code=result.error_code or "EXECUTION_VALIDATION_FAILED",
                message=result.message or "Second-level execution validation failed.",
                details=result.details,
                plan=plan,
                acquisition_results=acquisition_results,
                validation=result,
                definition=definition,
                save_decision=save_decision,
                explanation=explanation,
                recoverable=result.recoverable,
            )

        explanation.append(
            self._step(
                SecondLevelAutoCompositionStage.EXECUTION_VALIDATION,
                SecondLevelCompositionExplanationStatus.COMPLETED,
                "Execution validation completed through P2-3 path.",
                {"run_id": result.run_id, "second_level_skill_id": definition.second_level_skill_id},
            )
        )
        return result

    async def _save(
        self,
        payload: SecondLevelAutoCompositionRequest,
        definition: SecondLevelSkillDefinition,
        validation_run_id: str,
        plan: SecondLevelCompositionPlan,
        acquisition_results: list[SkillAcquisitionResult],
        validation: SecondLevelSkillExecutionResult,
        explanation: list[SecondLevelCompositionExplanationStep],
    ) -> PersonalAssetResult | SecondLevelAutoCompositionFailure:
        request = SavePersonalAssetRequest(
            user_id=payload.user_id,
            source_second_level_skill_id=definition.second_level_skill_id,
            display_name=payload.display_name or plan.name,
            description=payload.description or plan.description,
            tags=payload.tags,
            source_run_id=payload.source_run_id,
            assembly_run_id=validation_run_id,
        )
        try:
            result = await self._maybe_await(self.save_second_level_skill_asset(request))
        except Exception as exc:
            result = PersonalAssetFailure(
                stage="persistence_failed",
                error_code="PERSONAL_SPACE_SAVE_EXCEPTION",
                message="Personal-space save raised an exception.",
                details={"reason": self._safe_error(exc)},
                recoverable=True,
            )

        if isinstance(result, PersonalAssetFailure):
            save_decision = SecondLevelSaveDecision(
                status=SecondLevelSaveDecisionStatus.FAILED,
                should_save=True,
                reason="Execution validation succeeded, but personal-space save failed.",
                failure=result,
            )
            explanation.append(
                self._step(
                    SecondLevelAutoCompositionStage.SAVE,
                    SecondLevelCompositionExplanationStatus.FAILED,
                    save_decision.reason,
                    {"error_code": result.error_code},
                )
            )
            return self._failure(
                stage=SecondLevelAutoCompositionFailureStage.SAVE_FAILED,
                error_code=result.error_code or "SAVE_FAILED",
                message=result.message or "Personal-space save failed.",
                details=result.details,
                plan=plan,
                acquisition_results=acquisition_results,
                validation=validation,
                definition=definition,
                save_decision=save_decision,
                explanation=explanation,
                recoverable=result.recoverable,
            )

        explanation.append(
            self._step(
                SecondLevelAutoCompositionStage.SAVE,
                SecondLevelCompositionExplanationStatus.COMPLETED,
                "Saved validated second-level skill to personal space.",
                {
                    "asset_id": result.asset.asset_id,
                    "second_level_skill_id": definition.second_level_skill_id,
                },
            )
        )
        return result

    @staticmethod
    async def _default_acquire_first_level_skill(request: SkillAcquisitionRequest):
        from modules.skill_lifecycle.public_api import acquire_first_level_skill

        return await acquire_first_level_skill(request)

    @staticmethod
    async def _default_assemble_second_level_skill(request: SecondLevelSkillAssemblyRequest):
        from modules.skill_lifecycle.public_api import assemble_second_level_skill

        return await assemble_second_level_skill(request)

    @staticmethod
    async def _default_execute_second_level_skill(request: SecondLevelSkillExecutionRequest):
        from modules.skill_lifecycle.public_api import execute_second_level_skill

        return await execute_second_level_skill(request)

    @staticmethod
    def _default_save_second_level_skill_asset(request: SavePersonalAssetRequest):
        from modules.personal_space.public_api import save_second_level_skill_asset

        return save_second_level_skill_asset(request)

    @staticmethod
    async def _maybe_await(value: Any) -> Any:
        if inspect.isawaitable(value):
            return await value
        return value

    def _failure(
        self,
        *,
        stage: SecondLevelAutoCompositionFailureStage,
        error_code: str,
        message: str,
        details: dict[str, Any] | None = None,
        recoverable: bool = False,
        plan: SecondLevelCompositionPlan | None = None,
        acquisition_results: list[SkillAcquisitionResult] | None = None,
        validation: SecondLevelSkillExecutionResult | SecondLevelSkillFailure | None = None,
        definition: SecondLevelSkillDefinition | None = None,
        save_decision: SecondLevelSaveDecision | None = None,
        explanation: list[SecondLevelCompositionExplanationStep] | None = None,
    ) -> SecondLevelAutoCompositionFailure:
        return SecondLevelAutoCompositionFailure(
            stage=stage,
            error_code=error_code,
            message=message,
            details=self._safe_details(details or {}),
            recoverable=recoverable,
            plan=plan,
            acquisition_results=acquisition_results or [],
            definition=definition,
            validation=validation,
            save_decision=save_decision,
            explanation=explanation or [],
        )

    def _step(
        self,
        stage: SecondLevelAutoCompositionStage,
        status: SecondLevelCompositionExplanationStatus,
        reason: str,
        metadata: dict[str, Any] | None = None,
    ) -> SecondLevelCompositionExplanationStep:
        return SecondLevelCompositionExplanationStep(
            stage=stage,
            status=status,
            reason=self._bounded(reason),
            metadata=self._safe_details(metadata or {}),
        )

    @staticmethod
    def _acquisition_explanation_status(
        result: SkillAcquisitionResult,
    ) -> SecondLevelCompositionExplanationStatus:
        if result.status in {
            SkillAcquisitionStatus.LOCAL_HIT,
            SkillAcquisitionStatus.REMOTE_INSTALL,
            SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK,
        }:
            return SecondLevelCompositionExplanationStatus.COMPLETED
        if result.status in {
            SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED,
            SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED,
        }:
            return SecondLevelCompositionExplanationStatus.PENDING
        return SecondLevelCompositionExplanationStatus.FAILED

    def _safe_details(self, details: dict[str, Any]) -> dict[str, Any]:
        safe: dict[str, Any] = {}
        for key, value in details.items():
            if isinstance(value, (str, int, float, bool)) or value is None:
                safe[key] = self._bounded(str(value)) if isinstance(value, str) else value
            elif isinstance(value, list):
                safe[key] = [self._bounded(str(item)) for item in value[:10]]
            elif isinstance(value, dict):
                if key == "continuation":
                    safe[key] = value
                else:
                    safe[key] = {
                        self._bounded(str(k)): self._bounded(str(v))
                        for k, v in list(value.items())[:10]
                    }
            else:
                safe[key] = self._bounded(str(value))
        return safe

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return SecondLevelAutoCompositionService._bounded(str(exc) or exc.__class__.__name__)

    @staticmethod
    def _bounded(text: str, limit: int = 500) -> str:
        value = (text or "").replace("\n", " ").strip()
        return value[:limit]


second_level_auto_composition_service = SecondLevelAutoCompositionService()
