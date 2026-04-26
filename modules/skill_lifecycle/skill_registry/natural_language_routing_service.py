from __future__ import annotations

import inspect
import json
import re
from pathlib import Path
from typing import Any, Awaitable, Callable, Iterable, Optional

from pydantic import ValidationError

from shared.config.backend_config import PROJECT_ROOT
from shared.config.backend_config import config
from shared.schemas.natural_language_routing import (
    CandidatePresentationSummary,
    CapabilityCoverage,
    CapabilitySummary,
    ConstraintMatchDecision,
    NaturalLanguageCapabilityContext,
    NaturalLanguageClassificationDecision,
    NaturalLanguageClassifierSource,
    NaturalLanguageNextAction,
    NaturalLanguageRouteExplanationStatus,
    NaturalLanguageRouteExplanationStep,
    NaturalLanguageRouteFailure,
    NaturalLanguageRouteFailureStage,
    NaturalLanguageRouteRequest,
    NaturalLanguageRouteResult,
    NaturalLanguageRouteStage,
    NaturalLanguageRouteStatus,
    NaturalLanguageRouteType,
    RouteConfirmationGate,
    SecondLevelCandidateSource,
    SecondLevelRouteCandidate,
)
from shared.schemas.personal_space import (
    PersonalAssetFailure,
    PersonalAssetListResult,
    PersonalSpaceSecondLevelSkillAsset,
)
from shared.schemas.second_level_auto_composition import (
    SecondLevelAutoCompositionFailure,
    SecondLevelAutoCompositionFailureStage,
    SecondLevelAutoCompositionRequest,
    SecondLevelAutoCompositionResult,
)
from shared.schemas.second_level_skill import (
    SecondLevelSkillDefinition,
    SecondLevelSkillStatus,
)


ListPersonalAssets = Callable[[str], PersonalAssetListResult | PersonalAssetFailure]
LoadSecondLevelSkill = Callable[[str], SecondLevelSkillDefinition]
ListSkillManifests = Callable[..., list[Any]]
LLMClassifier = Callable[
    [NaturalLanguageRouteRequest, NaturalLanguageCapabilityContext],
    Awaitable[NaturalLanguageClassificationDecision | dict[str, Any]] | NaturalLanguageClassificationDecision | dict[str, Any],
]
LLMConstraintMatcher = Callable[
    [str, dict[str, Any]],
    Awaitable[ConstraintMatchDecision | dict[str, Any]] | ConstraintMatchDecision | dict[str, Any],
]
AutoComposeSecondLevelSkill = Callable[
    [SecondLevelAutoCompositionRequest], Awaitable[SecondLevelAutoCompositionResult | SecondLevelAutoCompositionFailure]
]


SECOND_LEVEL_ROOT = PROJECT_ROOT / "skills" / "second_level"


class NaturalLanguageRoutingService:
    def __init__(
        self,
        *,
        list_personal_assets: Optional[ListPersonalAssets] = None,
        load_second_level_skill: Optional[LoadSecondLevelSkill] = None,
        auto_compose_second_level_skill: Optional[AutoComposeSecondLevelSkill] = None,
        list_skill_manifests: Optional[ListSkillManifests] = None,
        llm_classifier: Optional[LLMClassifier] = None,
        llm_constraint_matcher: Optional[LLMConstraintMatcher] = None,
        second_level_root: Path | None = None,
    ) -> None:
        self.list_personal_assets = list_personal_assets or self._default_list_personal_assets
        self.load_second_level_skill = load_second_level_skill or self._default_load_second_level_skill
        self.auto_compose_second_level_skill = (
            auto_compose_second_level_skill
            or self._default_auto_compose_second_level_skill
        )
        self.list_skill_manifests = list_skill_manifests or self._default_list_skill_manifests
        self.llm_classifier = llm_classifier or self._default_llm_classifier
        self.llm_constraint_matcher = llm_constraint_matcher or self._default_llm_constraint_matcher
        self.second_level_root = second_level_root or SECOND_LEVEL_ROOT

    async def route(
        self, request: NaturalLanguageRouteRequest | dict[str, Any]
    ) -> NaturalLanguageRouteResult | NaturalLanguageRouteFailure:
        explanation: list[NaturalLanguageRouteExplanationStep] = []
        try:
            payload = (
                request
                if isinstance(request, NaturalLanguageRouteRequest)
                else NaturalLanguageRouteRequest(**request)
            )
        except (ValidationError, ValueError) as exc:
            return self._failure(
                NaturalLanguageRouteFailureStage.CONTRACT_VALIDATION_FAILED,
                "INVALID_ROUTE_REQUEST",
                "Natural-language route request is invalid.",
                {"reason": self._safe_error(exc)},
                explanation,
                recoverable=True,
            )

        capability_context = self._capability_context(payload)
        decision = await self._classify_with_assistance(payload, capability_context)
        route_type = decision.route_type
        reason = decision.reason
        explanation.append(
            self._step(
                NaturalLanguageRouteStage.CLASSIFICATION,
                NaturalLanguageRouteExplanationStatus.COMPLETED,
                reason,
                {
                    "route_type": route_type.value,
                    "classifier_source": decision.classifier_source.value,
                    "confidence": decision.confidence,
                    "fallback_reason": decision.fallback_reason,
                },
            )
        )

        if route_type == NaturalLanguageRouteType.CHAT_ONLY:
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.ROUTED,
                route_type=route_type,
                next_action=NaturalLanguageNextAction.CHAT_ONLY,
                classification_reason=reason,
                explanation=explanation,
                classification=decision,
                capability_context=capability_context,
            )

        if route_type == NaturalLanguageRouteType.FIRST_LEVEL_ROUTE:
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.ROUTED,
                route_type=route_type,
                next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
                classification_reason=reason,
                first_level_query=payload.user_input,
                explanation=explanation,
                classification=decision,
                capability_context=capability_context,
            )

        if route_type == NaturalLanguageRouteType.CLARIFICATION_REQUIRED:
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.CLARIFICATION_REQUIRED,
                route_type=route_type,
                next_action=NaturalLanguageNextAction.CLARIFY,
                classification_reason=reason,
                clarification_questions=[
                    "请补充你希望完成的具体目标、输入信息和期望输出。",
                ],
                explanation=explanation,
                classification=decision,
                capability_context=capability_context,
            )

        candidates = await self._search_candidates(
            payload,
            explanation,
            required_capability_areas=decision.required_capability_areas,
        )
        if isinstance(candidates, NaturalLanguageRouteFailure):
            return candidates

        if candidates:
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.CONFIRMATION_REQUIRED,
                route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
                next_action=NaturalLanguageNextAction.CONFIRM_SECOND_LEVEL_CANDIDATE,
                classification_reason=reason,
                candidates=candidates[: payload.candidate_limit],
                explanation=explanation,
                classification=decision,
                capability_context=capability_context,
            )

        if (
            decision.whether_existing_second_level_may_match
            and decision.confidence >= 0.7
            and payload.min_candidate_score > 0
        ):
            explanation.append(
                self._step(
                    NaturalLanguageRouteStage.LOCAL_DEFINITION_SEARCH,
                    NaturalLanguageRouteExplanationStatus.COMPLETED,
                    "LLM classifier indicated an existing second-level skill may match; retried local search with relaxed threshold.",
                    {"previous_min_candidate_score": payload.min_candidate_score},
                )
            )
            relaxed_payload = payload.model_copy(update={"min_candidate_score": 0.0})
            relaxed_candidates = await self._search_candidates(
                relaxed_payload,
                explanation,
                required_capability_areas=decision.required_capability_areas,
            )
            if isinstance(relaxed_candidates, NaturalLanguageRouteFailure):
                return relaxed_candidates
            if relaxed_candidates:
                return NaturalLanguageRouteResult(
                    status=NaturalLanguageRouteStatus.CONFIRMATION_REQUIRED,
                    route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
                    next_action=NaturalLanguageNextAction.CONFIRM_SECOND_LEVEL_CANDIDATE,
                    classification_reason=reason,
                    candidates=relaxed_candidates[: payload.candidate_limit],
                    explanation=explanation,
                    classification=decision,
                    capability_context=capability_context,
                )

        if not payload.allow_auto_compose_fallback:
            explanation.append(
                self._step(
                    NaturalLanguageRouteStage.AUTO_COMPOSE_FALLBACK,
                    NaturalLanguageRouteExplanationStatus.SKIPPED,
                    "Auto-composition fallback is disabled by request.",
                )
            )
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.CLARIFICATION_REQUIRED,
                route_type=NaturalLanguageRouteType.CLARIFICATION_REQUIRED,
                next_action=NaturalLanguageNextAction.CLARIFY,
                classification_reason="No local second-level skill matched and fallback is disabled.",
                clarification_questions=[
                    "没有找到本地可复用能力。请确认是否要自动创建新的可复用能力。",
                ],
                explanation=explanation,
                classification=decision,
                capability_context=capability_context,
            )

        return await self._fallback_auto_compose(payload, reason, explanation, decision, capability_context)

    async def _classify_with_assistance(
        self,
        payload: NaturalLanguageRouteRequest,
        capability_context: NaturalLanguageCapabilityContext,
    ) -> NaturalLanguageClassificationDecision:
        deterministic_type, deterministic_reason = self._guardrail_route(payload.user_input)
        fallback = NaturalLanguageClassificationDecision(
            route_type=deterministic_type,
            confidence=0.55,
            reason=deterministic_reason,
            candidate_need_summary=payload.user_input[:240],
            suggested_required_inputs=["query"] if deterministic_type != NaturalLanguageRouteType.CHAT_ONLY else [],
            required_capability_areas=[],
            first_level_coverage={
                "policy_source": "deterministic_guardrail",
                "reason": "No LLM-derived capability coverage was available.",
            },
            whether_existing_second_level_may_match=bool(capability_context.second_level_definitions or capability_context.personal_space_assets),
            whether_first_level_is_enough=deterministic_type == NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
            classifier_source=NaturalLanguageClassifierSource.DETERMINISTIC,
        )
        try:
            raw = await self._maybe_await(self.llm_classifier(payload, capability_context))
            decision = (
                raw
                if isinstance(raw, NaturalLanguageClassificationDecision)
                else NaturalLanguageClassificationDecision.model_validate(raw)
            )
        except Exception as exc:
            return fallback.model_copy(
                update={
                    "classifier_source": NaturalLanguageClassifierSource.FALLBACK,
                    "fallback_reason": f"llm_classifier_failed:{self._safe_error(exc)}",
                }
            )

        if decision.confidence < 0.45:
            return fallback.model_copy(
                update={
                    "classifier_source": NaturalLanguageClassifierSource.FALLBACK,
                    "fallback_reason": "llm_confidence_too_low",
                }
            )
        if decision.route_type == NaturalLanguageRouteType.CHAT_ONLY and decision.required_capability_areas:
            return decision.model_copy(
                update={
                    "route_type": NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
                    "whether_first_level_is_enough": False,
                    "classifier_source": NaturalLanguageClassifierSource.FALLBACK,
                    "fallback_reason": "llm_chat_decision_conflicted_with_declared_capability_need",
                }
            )
        if (
            decision.route_type == NaturalLanguageRouteType.CHAT_ONLY
            and deterministic_type != NaturalLanguageRouteType.CLARIFICATION_REQUIRED
        ):
            return fallback.model_copy(
                update={
                    "classifier_source": NaturalLanguageClassifierSource.FALLBACK,
                    "fallback_reason": "llm_chat_decision_conflicted_with_guardrail_route",
                }
            )
        insufficient = self._first_level_insufficient_coverage_correction(
            decision=decision,
            payload=payload,
            capability_context=capability_context,
        )
        if insufficient is not None:
            return insufficient
        correction = self._first_level_sufficiency_correction(
            decision=decision,
            payload=payload,
            capability_context=capability_context,
        )
        if correction is not None:
            return correction
        return decision.model_copy(update={"classifier_source": NaturalLanguageClassifierSource.LLM})

    def _first_level_insufficient_coverage_correction(
        self,
        *,
        decision: NaturalLanguageClassificationDecision,
        payload: NaturalLanguageRouteRequest,
        capability_context: NaturalLanguageCapabilityContext,
    ) -> NaturalLanguageClassificationDecision | None:
        if decision.route_type != NaturalLanguageRouteType.FIRST_LEVEL_ROUTE:
            return None
        required = [
            _normalize_capability_area(item)
            for item in decision.required_capability_areas
            if _normalize_capability_area(item)
        ]
        if len(required) < 2:
            return None
        sufficient = None
        for capability in capability_context.first_level_skills:
            covered = self._declared_capability_areas(capability.model_dump(mode="json"))
            if set(required).issubset(covered):
                sufficient = capability
                break
        if sufficient is not None:
            return None
        return decision.model_copy(
            update={
                "route_type": NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
                "confidence": max(decision.confidence, 0.72),
                "reason": (
                    "Corrected to second-level route because no single first-level "
                    "capability covers all required capability areas."
                ),
                "candidate_need_summary": decision.candidate_need_summary or payload.user_input[:240],
                "whether_first_level_is_enough": False,
                "whether_existing_second_level_may_match": decision.whether_existing_second_level_may_match,
                "classifier_source": NaturalLanguageClassifierSource.FALLBACK,
                "fallback_reason": (
                    "first_level_capability_coverage_insufficient:"
                    + ",".join(required)
                ),
                "first_level_coverage": {
                    "policy_source": decision.classifier_source.value,
                    "required_capability_areas": required,
                    "checked_against": [
                        {
                            "source": capability.source,
                            "identifier": capability.identifier,
                            "declared_capability_areas": sorted(
                                self._declared_capability_areas(capability.model_dump(mode="json"))
                            ),
                        }
                        for capability in capability_context.first_level_skills
                    ],
                },
            }
        )

    async def _default_llm_classifier(
        self,
        payload: NaturalLanguageRouteRequest,
        capability_context: NaturalLanguageCapabilityContext,
    ) -> NaturalLanguageClassificationDecision:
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

        prompt = {
            "user_input": payload.user_input,
            "capability_context": capability_context.model_dump(mode="json"),
            "allowed_route_types": [item.value for item in NaturalLanguageRouteType],
                "output_schema": {
                    "route_type": "chat_only | first_level_route | second_level_route | clarification_required",
                    "confidence": "0..1",
                    "reason": "short user-safe reason",
                    "candidate_need_summary": "short need summary",
                    "suggested_required_inputs": ["query"],
                    "required_capability_areas": [
                        "capability area identifiers required by the user request, using available first-level manifest domains/resources/intents where possible"
                    ],
                    "first_level_coverage": {
                        "covered_by_single_first_level": False,
                        "candidate_identifier": "",
                        "covered_capability_areas": [],
                        "missing_capability_areas": [],
                        "policy_reason": "coverage decision based on capability_context, not keywords",
                    },
                    "whether_existing_second_level_may_match": False,
                    "whether_first_level_is_enough": False,
                },
        }
        raw = await LLM().ask(
            [
                {
                    "role": "user",
                    "content": (
                        "Classify this OpenUniflo natural-language request. "
                        "Return exactly one JSON object matching output_schema. "
                        "Do not execute skills, do not use memory/recommendation/learning, "
                        "Derive required_capability_areas from the user's goal and compare them with "
                        "the capability_context first-level manifest declarations. A first_level_route is "
                        "allowed only when one declared first-level capability covers all required areas. "
                        "If the user clearly asks for a reusable, multi-step, repeated, or workflow-like task "
                        "and no existing capability matches, choose second_level_route so the P2-5 fallback can create a candidate. "
                        "If the user asks for one-shot search, lookup, recommendation, or data retrieval, keep first_level_route even when the request has multiple filters such as audience, nearby location, cuisine, price, date, or child-friendly constraints, as long as one first-level capability can satisfy it. "
                        "Do not upgrade to second_level_route only because the request mentions multiple constraints. "
                        "Use clarification_required only when the user goal, inputs, or expected output are genuinely missing. "
                        "and do not include markdown.\n"
                        + json.dumps(prompt, ensure_ascii=False)
                    ),
                }
            ],
            stream=False,
            temperature=0,
        )
        data = self._json_object(raw)
        if not data:
            raise ValueError("LLM classifier did not return a JSON object")
        return NaturalLanguageClassificationDecision.model_validate(data)

    async def _default_llm_constraint_matcher(
        self,
        user_input: str,
        capability_summary: dict[str, Any],
    ) -> ConstraintMatchDecision:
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

        prompt = {
            "user_input": user_input,
            "candidate": capability_summary,
            "output_schema": {
                "is_match": True,
                "confidence": "0..1",
                "matched_constraints": ["constraints that align"],
                "mismatched_constraints": ["explicit conflicts"],
                "missing_constraints": ["important user constraints not covered"],
                "reason": "short reason",
            },
        }
        raw = await LLM().ask(
            [
                {
                    "role": "user",
                    "content": (
                        "Decide whether this OpenUniflo reusable skill candidate matches the user's current request. "
                        "Use semantic constraints, not fixed domain lists: task object, business domain, location, time, resources, people, entities, and saved default inputs all matter. "
                        "If the user explicitly asks for one object/location/domain/entity and the candidate is clearly for another, return is_match=false with high confidence. "
                        "Return exactly one JSON object matching output_schema, with no markdown.\n"
                        + json.dumps(prompt, ensure_ascii=False)
                    ),
                }
            ],
            stream=False,
            temperature=0,
        )
        data = self._json_object(raw)
        if not data:
            raise ValueError("LLM constraint matcher did not return a JSON object")
        return ConstraintMatchDecision.model_validate(data)

    def _capability_context(
        self, payload: NaturalLanguageRouteRequest
    ) -> NaturalLanguageCapabilityContext:
        first_level: list[CapabilitySummary] = []
        try:
            for manifest in self.list_skill_manifests()[:20]:
                capabilities = getattr(manifest, "capabilities", None)
                first_level.append(
                    CapabilitySummary(
                        source="local_first_level_manifest",
                        identifier=getattr(manifest, "skill_id", ""),
                        name=getattr(manifest, "name", ""),
                        description=getattr(manifest, "description", ""),
                        tags=list(getattr(capabilities, "domains", []) or []),
                        metadata={
                            "platform": getattr(manifest, "platform", ""),
                            "category": getattr(manifest, "category", ""),
                            "resources": list(getattr(capabilities, "resources", []) or []),
                            "intents": list(getattr(capabilities, "intents", []) or []),
                        },
                    )
                )
        except Exception:
            first_level = []

        second_level = [
            CapabilitySummary(
                source="local_second_level_definition",
                identifier=definition.second_level_skill_id,
                name=definition.name,
                description=definition.description,
                user_goal=definition.user_goal,
                intent=definition.intent,
                required_inputs=list(definition.input_contract.required),
            )
            for definition in list(self._iter_local_definitions())[:20]
        ]

        personal_assets: list[CapabilitySummary] = []
        try:
            listed = self.list_personal_assets(payload.user_id)
            if not isinstance(listed, PersonalAssetFailure):
                for asset in listed.items[:20]:
                    personal_assets.append(
                        CapabilitySummary(
                            source="personal_space_asset",
                            identifier=asset.asset_id,
                            name=asset.display_name,
                            description=asset.description,
                            tags=asset.tags,
                            metadata={
                                "source_second_level_skill_id": asset.source_second_level_skill_id,
                                "status": asset.status.value,
                            },
                        )
                    )
        except Exception:
            personal_assets = []

        return NaturalLanguageCapabilityContext(
            first_level_skills=first_level,
            second_level_definitions=second_level,
            personal_space_assets=personal_assets,
            pending_state_summary=payload.pending_state_summary,
        )

    def _first_level_sufficiency_correction(
        self,
        *,
        decision: NaturalLanguageClassificationDecision,
        payload: NaturalLanguageRouteRequest,
        capability_context: NaturalLanguageCapabilityContext,
    ) -> NaturalLanguageClassificationDecision | None:
        if decision.route_type != NaturalLanguageRouteType.SECOND_LEVEL_ROUTE:
            return None
        if decision.whether_first_level_is_enough and decision.confidence >= 0.7:
            return decision.model_copy(update={"classifier_source": NaturalLanguageClassifierSource.LLM})
        required = [
            _normalize_capability_area(item)
            for item in decision.required_capability_areas
            if _normalize_capability_area(item)
        ]
        if required:
            coverage = decision.first_level_coverage or {}
            if coverage.get("covered_by_single_first_level") is False:
                return None
            candidate = self._single_declared_first_level_covering(
                required,
                capability_context.first_level_skills,
            )
            if candidate is None:
                return None
            return decision.model_copy(
                update={
                    "route_type": NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
                    "confidence": max(0.65, min(decision.confidence, 0.85)),
                    "reason": (
                        "Corrected to first-level route because one declared local "
                        "first-level capability covers all LLM-derived required areas."
                    ),
                    "candidate_need_summary": decision.candidate_need_summary or payload.user_input[:240],
                    "whether_first_level_is_enough": True,
                    "whether_existing_second_level_may_match": False,
                    "classifier_source": NaturalLanguageClassifierSource.FALLBACK,
                    "fallback_reason": (
                        "first_level_capability_sufficiency_correction:"
                        f"{candidate.source}:{candidate.identifier}"
                    ),
                }
            )
    def _single_declared_first_level_covering(
        self,
        required: list[str],
        capabilities: list[CapabilitySummary],
    ) -> CapabilitySummary | None:
        needed = set(required)
        for capability in capabilities:
            covered = self._declared_capability_areas(capability.model_dump(mode="json"))
            if needed.issubset(covered):
                return capability
        return None

    def _guardrail_route(self, text: str) -> tuple[NaturalLanguageRouteType, str]:
        compact = re.sub(r"\s+", "", text or "")
        if len(compact) <= 3:
            return (
                NaturalLanguageRouteType.CLARIFICATION_REQUIRED,
                "Input is too short to determine a concrete task.",
            )
        return (
            NaturalLanguageRouteType.CLARIFICATION_REQUIRED,
            "LLM-derived route policy is required for natural-language routing.",
        )

    def _classify(self, text: str) -> tuple[NaturalLanguageRouteType, str]:
        return self._guardrail_route(text)

    async def _search_candidates(
        self,
        payload: NaturalLanguageRouteRequest,
        explanation: list[NaturalLanguageRouteExplanationStep],
        *,
        required_capability_areas: list[str] | None = None,
    ) -> list[SecondLevelRouteCandidate] | NaturalLanguageRouteFailure:
        merged: dict[str, SecondLevelRouteCandidate] = {}
        personal_count = 0
        stale_assets = 0
        try:
            listed = self.list_personal_assets(payload.user_id)
        except Exception as exc:
            return self._failure(
                NaturalLanguageRouteFailureStage.PERSONAL_SPACE_SEARCH_FAILED,
                "PERSONAL_SPACE_SEARCH_FAILED",
                "Failed to search personal-space second-level skill assets.",
                {"reason": self._safe_error(exc)},
                explanation,
                recoverable=True,
            )

        if isinstance(listed, PersonalAssetFailure):
            explanation.append(
                self._step(
                    NaturalLanguageRouteStage.PERSONAL_SPACE_SEARCH,
                    NaturalLanguageRouteExplanationStatus.FAILED,
                    "Personal-space search returned a structured failure.",
                    {"error_code": listed.error_code},
                )
            )
        else:
            for asset in listed.items:
                candidate = await self._candidate_from_asset(
                    asset,
                    payload,
                    required_capability_areas=required_capability_areas,
                )
                if candidate is None:
                    stale_assets += 1
                    continue
                personal_count += 1
                if (
                    candidate.score >= payload.min_candidate_score
                    and not self._is_confident_constraint_mismatch(candidate.capability_coverage)
                ):
                    merged[candidate.second_level_skill_id] = candidate
            explanation.append(
                self._step(
                    NaturalLanguageRouteStage.PERSONAL_SPACE_SEARCH,
                    NaturalLanguageRouteExplanationStatus.COMPLETED,
                    "Searched personal-space second-level skill assets.",
                    {"candidate_count": personal_count, "stale_assets": stale_assets},
                )
            )

        local_count = 0
        skipped = 0
        try:
            for definition in self._iter_local_definitions():
                local_count += 1
                candidate = await self._candidate_from_definition(
                    definition,
                    payload,
                    required_capability_areas=required_capability_areas,
                )
                if candidate.score < payload.min_candidate_score:
                    continue
                if self._is_confident_constraint_mismatch(candidate.capability_coverage):
                    continue
                if candidate.second_level_skill_id not in merged:
                    merged[candidate.second_level_skill_id] = candidate
        except Exception as exc:
            return self._failure(
                NaturalLanguageRouteFailureStage.LOCAL_DEFINITION_SEARCH_FAILED,
                "LOCAL_DEFINITION_SEARCH_FAILED",
                "Failed to search local second-level skill definitions.",
                {"reason": self._safe_error(exc)},
                explanation,
                recoverable=True,
            )
        explanation.append(
            self._step(
                NaturalLanguageRouteStage.LOCAL_DEFINITION_SEARCH,
                NaturalLanguageRouteExplanationStatus.COMPLETED,
                "Searched local second-level skill definitions.",
                {"definition_count": local_count, "skipped": skipped},
            )
        )

        return sorted(merged.values(), key=lambda item: item.score, reverse=True)

    async def _candidate_from_asset(
        self,
        asset: PersonalSpaceSecondLevelSkillAsset,
        payload: NaturalLanguageRouteRequest,
        *,
        required_capability_areas: list[str] | None = None,
    ) -> SecondLevelRouteCandidate | None:
        try:
            definition = self.load_second_level_skill(asset.source_second_level_skill_id)
        except Exception:
            return None
        candidate = await self._candidate_from_definition(
            definition,
            payload,
            source=SecondLevelCandidateSource.PERSONAL_SPACE_ASSET,
            asset=asset,
            required_capability_areas=required_capability_areas,
        )
        if not self._is_confident_constraint_mismatch(candidate.capability_coverage):
            candidate.score = min(1.0, candidate.score + 0.08)
            candidate.match_reasons.append("Matched a user-owned personal-space asset.")
        return candidate

    async def _candidate_from_definition(
        self,
        definition: SecondLevelSkillDefinition,
        payload: NaturalLanguageRouteRequest,
        *,
        source: SecondLevelCandidateSource = SecondLevelCandidateSource.LOCAL_SECOND_LEVEL_DEFINITION,
        asset: PersonalSpaceSecondLevelSkillAsset | None = None,
        required_capability_areas: list[str] | None = None,
    ) -> SecondLevelRouteCandidate:
        score, reasons = self._score(payload.user_input, definition, asset)
        required_inputs = list(definition.input_contract.required)
        capability = self._capability_summary(definition, asset)
        coverage = self._capability_coverage(
            payload.user_input,
            capability,
            required_capability_areas=required_capability_areas,
        )
        constraint_match = await self._constraint_match(payload.user_input, capability)
        coverage.constraint_match = constraint_match.model_dump(mode="json")
        if constraint_match.confidence >= 0.65 and not constraint_match.is_match:
            score = max(0.0, score - 0.55)
            if "constraint_match" not in coverage.missing_capability_areas:
                coverage.missing_capability_areas.append("constraint_match")
            coverage.coverage_sufficient = False
            coverage.coverage_reason = (
                "LLM constraint matcher found mismatched constraints: "
                + "; ".join(constraint_match.mismatched_constraints or [constraint_match.reason])
            )
            reasons.append(coverage.coverage_reason)
        if coverage.required_capability_areas and not coverage.coverage_sufficient:
            score = max(0.0, score - 0.22)
            reasons.append(coverage.coverage_reason)
        presentation = self._candidate_presentation(
            source=source.value,
            score=score,
            reasons=reasons,
            required_inputs=required_inputs,
            capability_summary=capability,
            input_output_summary=self._input_output_summary(definition),
            capability_coverage=coverage,
        )
        if presentation.is_mock_or_demo and "mock" not in payload.user_input.lower():
            score = max(0.0, score - 0.3)
        return SecondLevelRouteCandidate(
            candidate_id=asset.asset_id if asset else definition.second_level_skill_id,
            source=source,
            score=score,
            match_reasons=reasons,
            why_suitable=self._why_suitable(definition, reasons),
            required_inputs=required_inputs,
            capability_summary=capability,
            capability_coverage=coverage,
            input_output_summary=self._input_output_summary(definition),
            presentation=presentation,
            second_level_skill_id=definition.second_level_skill_id,
            asset_id=asset.asset_id if asset else "",
            definition=definition,
            confirmation=RouteConfirmationGate(required_inputs=required_inputs),
        )

    async def _fallback_auto_compose(
        self,
        payload: NaturalLanguageRouteRequest,
        reason: str,
        explanation: list[NaturalLanguageRouteExplanationStep],
        decision: NaturalLanguageClassificationDecision | None = None,
        capability_context: NaturalLanguageCapabilityContext | None = None,
    ) -> NaturalLanguageRouteResult | NaturalLanguageRouteFailure:
        request = SecondLevelAutoCompositionRequest(
            user_need=payload.user_input,
            user_id=payload.user_id,
            validation_inputs=payload.auto_compose_validation_inputs
            or self._validation_inputs_from_text(payload.user_input),
            auto_save=False,
            allow_remote_search=False,
            allow_create_fallback=True,
            source_run_id=payload.source_run_id,
        )
        try:
            result = await self._maybe_await(self.auto_compose_second_level_skill(request))
        except Exception as exc:
            explanation.append(
                self._step(
                    NaturalLanguageRouteStage.AUTO_COMPOSE_FALLBACK,
                    NaturalLanguageRouteExplanationStatus.FAILED,
                    "P2-5 fallback raised an exception.",
                )
            )
            return self._failure(
                NaturalLanguageRouteFailureStage.AUTO_COMPOSE_FALLBACK_FAILED,
                "AUTO_COMPOSE_FALLBACK_EXCEPTION",
                "P2-5 auto-composition fallback failed.",
                {"reason": self._safe_error(exc)},
                explanation,
                recoverable=True,
            )

        explanation.append(
            self._step(
                NaturalLanguageRouteStage.AUTO_COMPOSE_FALLBACK,
                (
                    NaturalLanguageRouteExplanationStatus.FAILED
                    if isinstance(result, SecondLevelAutoCompositionFailure)
                    else NaturalLanguageRouteExplanationStatus.COMPLETED
                ),
                "Called P2-5 auto-composition fallback after local miss.",
                {"status": getattr(result, "status", "")},
            )
        )
        if isinstance(result, SecondLevelAutoCompositionFailure):
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.FAILED,
                route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
                next_action=NaturalLanguageNextAction.FAILED,
                classification_reason=result.message,
                fallback_result=result,
                explanation=explanation,
                classification=decision,
                capability_context=capability_context,
            )

        definition = result.definition
        required_inputs = list(definition.input_contract.required)
        candidate = SecondLevelRouteCandidate(
            candidate_id=definition.second_level_skill_id,
            source=SecondLevelCandidateSource.AUTO_COMPOSED,
            score=1.0,
            match_reasons=["No local second-level candidate matched; P2-5 created a new candidate."],
            why_suitable=result.plan.rationale
            or "P2-5 generated this reusable second-level skill candidate for the current need.",
            required_inputs=required_inputs,
            capability_summary=self._capability_summary(definition, None),
            capability_coverage=self._capability_coverage(
                payload.user_input,
                self._capability_summary(definition, None),
                required_capability_areas=decision.required_capability_areas if decision else None,
            ),
            input_output_summary=self._input_output_summary(definition),
            presentation=self._candidate_presentation(
                source=SecondLevelCandidateSource.AUTO_COMPOSED.value,
                score=1.0,
                reasons=["No local second-level candidate matched; P2-5 created a new candidate."],
                required_inputs=required_inputs,
                capability_summary=self._capability_summary(definition, None),
                input_output_summary=self._input_output_summary(definition),
                capability_coverage=self._capability_coverage(
                    payload.user_input,
                    self._capability_summary(definition, None),
                    required_capability_areas=decision.required_capability_areas if decision else None,
                ),
            ),
            second_level_skill_id=definition.second_level_skill_id,
            definition=definition,
            auto_composition=result,
            confirmation=RouteConfirmationGate(
                reason="P2-5 created this candidate; user confirmation is required before P2-6B execution.",
                required_inputs=required_inputs,
            ),
        )
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.CONFIRMATION_REQUIRED,
            route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            next_action=NaturalLanguageNextAction.CONFIRM_SECOND_LEVEL_CANDIDATE,
            classification_reason=reason,
            candidates=[candidate],
            fallback_result=result,
            explanation=explanation,
            classification=decision,
            capability_context=capability_context,
        )

    def _iter_local_definitions(self) -> Iterable[SecondLevelSkillDefinition]:
        if not self.second_level_root.exists():
            return []
        definitions: list[SecondLevelSkillDefinition] = []
        for path in sorted(self.second_level_root.glob("*/definition.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                definition = SecondLevelSkillDefinition.model_validate(payload)
            except Exception:
                continue
            if definition.status == SecondLevelSkillStatus.ACTIVE:
                definitions.append(definition)
        return definitions

    def _score(
        self,
        user_input: str,
        definition: SecondLevelSkillDefinition,
        asset: PersonalSpaceSecondLevelSkillAsset | None,
    ) -> tuple[float, list[str]]:
        query_tokens = self._tokens(user_input)
        metadata_parts = [
            definition.name,
            definition.description,
            definition.user_goal,
            definition.intent,
            " ".join(asset.tags if asset else []),
            asset.display_name if asset else "",
            asset.description if asset else "",
        ]
        for ref in definition.first_level_skill_refs:
            metadata_parts.extend(
                [ref.name, ref.skill_id, ref.platform, ref.category, ref.source_type]
            )
        metadata = " ".join(str(part or "") for part in metadata_parts)
        metadata_tokens = set(self._tokens(metadata))
        matched = sorted(token for token in query_tokens if token in metadata_tokens)
        score = min(0.72, len(matched) / max(len(query_tokens), 1))
        lower_query = user_input.lower()
        lower_metadata = metadata.lower()
        reasons: list[str] = []
        if matched:
            reasons.append(f"Matched metadata terms: {', '.join(matched[:8])}.")
        if definition.intent and definition.intent.lower() in lower_query:
            score += 0.18
            reasons.append("Intent directly appears in the request.")
        if any(part and part.lower() in lower_query for part in [definition.name, asset.display_name if asset else ""]):
            score += 0.18
            reasons.append("Candidate name directly appears in the request.")
        if not reasons:
            reasons.append("Candidate metadata has limited overlap with the request.")
        return min(1.0, score), reasons

    @staticmethod
    def _tokens(text: str) -> list[str]:
        lowered = (text or "").lower()
        tokens = re.findall(r"[a-z0-9_]+|[\u4e00-\u9fff]+", lowered)
        expanded: list[str] = []
        stopwords = {"the", "and", "for", "with", "this", "that", "please", "帮我"}
        for token in tokens:
            if token in stopwords:
                continue
            expanded.append(token)
            if re.fullmatch(r"[\u4e00-\u9fff]+", token) and len(token) > 1:
                expanded.extend(token[index : index + 2] for index in range(len(token) - 1))
        return list(dict.fromkeys(item for item in expanded if item))

    @staticmethod
    def _capability_summary(
        definition: SecondLevelSkillDefinition,
        asset: PersonalSpaceSecondLevelSkillAsset | None,
    ) -> dict[str, Any]:
        return {
            "name": asset.display_name if asset else definition.name,
            "description": asset.description if asset else definition.description,
            "definition_name": definition.name,
            "user_goal": definition.user_goal,
            "intent": definition.intent,
            "tags": asset.tags if asset else [],
            "asset_inputs": {
                "default_inputs": asset.default_inputs,
                "last_successful_inputs": asset.last_successful_inputs,
            }
            if asset
            else {},
            "first_level_refs": [
                NaturalLanguageRoutingService._first_level_ref_capability_summary(
                    {
                    "skill_id": ref.skill_id,
                    "name": ref.name,
                    "platform": ref.platform,
                    "category": ref.category,
                    "source_type": ref.source_type,
                    "source_ref": ref.source_ref,
                    }
                )
                for ref in definition.first_level_skill_refs
            ],
        }

    @staticmethod
    def _first_level_ref_capability_summary(ref: dict[str, Any]) -> dict[str, Any]:
        summary = dict(ref)
        manifest = NaturalLanguageRoutingService._load_ref_manifest(summary)
        if manifest:
            capabilities = manifest.get("capabilities") if isinstance(manifest, dict) else {}
            metadata = summary.get("metadata") if isinstance(summary.get("metadata"), dict) else {}
            if isinstance(capabilities, dict):
                metadata = {
                    **metadata,
                    "domains": capabilities.get("domains") or metadata.get("domains") or [],
                    "resources": capabilities.get("resources") or metadata.get("resources") or [],
                    "intents": capabilities.get("intents") or metadata.get("intents") or [],
                    "capability_areas": capabilities.get("capability_areas")
                    or metadata.get("capability_areas")
                    or [],
                }
            summary["metadata"] = metadata
        return summary

    @staticmethod
    def _load_ref_manifest(ref: dict[str, Any]) -> dict[str, Any]:
        candidates: list[Path] = []
        for value in (ref.get("skill_id"), ref.get("source_ref")):
            text = str(value or "").strip()
            if not text:
                continue
            path = Path(text)
            if not path.is_absolute():
                path = PROJECT_ROOT / path
            candidates.extend([path / "manifest.json", path / "skill.json"])
        for path in candidates:
            try:
                if path.exists() and path.is_file():
                    data = json.loads(path.read_text(encoding="utf-8"))
                    if isinstance(data, dict):
                        return data
            except Exception:
                continue
        return {}

    async def _constraint_match(
        self,
        user_input: str,
        capability_summary: dict[str, Any],
    ) -> ConstraintMatchDecision:
        try:
            raw = await self._maybe_await(
                self.llm_constraint_matcher(user_input, capability_summary)
            )
            decision = (
                raw
                if isinstance(raw, ConstraintMatchDecision)
                else ConstraintMatchDecision.model_validate(raw)
            )
        except Exception as exc:
            return ConstraintMatchDecision(
                is_match=True,
                confidence=0.0,
                reason="Constraint matcher unavailable; leaving candidate neutral.",
                source=NaturalLanguageClassifierSource.FALLBACK,
                fallback_reason=f"constraint_matcher_failed:{self._safe_error(exc)}",
            )
        if decision.confidence < 0.45:
            return decision.model_copy(
                update={
                    "is_match": True,
                    "source": NaturalLanguageClassifierSource.FALLBACK,
                    "fallback_reason": "constraint_match_confidence_too_low",
                }
            )
        return decision.model_copy(update={"source": NaturalLanguageClassifierSource.LLM})

    @staticmethod
    def _is_confident_constraint_mismatch(coverage: CapabilityCoverage) -> bool:
        match = coverage.constraint_match or {}
        return bool(
            match.get("is_match") is False
            and float(match.get("confidence") or 0.0) >= 0.65
        )

    @staticmethod
    def _input_output_summary(definition: SecondLevelSkillDefinition) -> dict[str, Any]:
        return {
            "required_inputs": list(definition.input_contract.required),
            "input_schema_summary": definition.input_contract.schema_summary,
            "output_schema": definition.output_contract.schema_,
            "output_summary": definition.output_contract.summary,
        }

    @staticmethod
    def _candidate_presentation(
        *,
        source: str,
        score: float,
        reasons: list[str],
        required_inputs: list[str],
        capability_summary: dict[str, Any],
        input_output_summary: dict[str, Any],
        capability_coverage: CapabilityCoverage | None = None,
    ) -> CandidatePresentationSummary:
        provider = NaturalLanguageRoutingService._provider_from_capability(capability_summary)
        serialized = json.dumps(
            {
                "source": source,
                "capability_summary": capability_summary,
                "input_output_summary": input_output_summary,
            },
            ensure_ascii=False,
        ).lower()
        is_mock = any(term in serialized for term in ["mock", "demo", "示例"])
        risks: list[str] = []
        if is_mock:
            provider = "mock"
            risks.append("mock/demo candidate; not a real provider validation success")
        if provider == "unknown":
            risks.append("provider metadata is unknown")
        if source == SecondLevelCandidateSource.AUTO_COMPOSED.value:
            risks.append("auto-composed candidate requires confirmation before execution")
        coverage = capability_coverage or CapabilityCoverage()
        if coverage.required_capability_areas and not coverage.coverage_sufficient:
            risks.append(
                "coverage insufficient: missing "
                + ", ".join(coverage.missing_capability_areas)
            )
        constraint_match = coverage.constraint_match or {}
        if constraint_match and constraint_match.get("is_match") is False:
            risks.append(
                "constraint mismatch: "
                + str(
                    constraint_match.get("reason")
                    or "; ".join(constraint_match.get("mismatched_constraints") or [])
                    or "candidate does not match current request constraints"
                )
            )
        return CandidatePresentationSummary(
            name=str(capability_summary.get("name") or capability_summary.get("definition_name") or ""),
            match_reason=" ".join(reasons[:2]) or f"candidate score={score:.2f}",
            source=source,
            provider=provider,
            required_inputs=required_inputs,
            expected_output=str(
                input_output_summary.get("output_summary")
                or input_output_summary.get("output_schema")
                or "DataResult summary"
            ),
            risks=risks,
            is_mock_or_demo=is_mock,
            required_capability_areas=coverage.required_capability_areas,
            covered_capability_areas=coverage.covered_capability_areas,
            missing_capability_areas=coverage.missing_capability_areas,
            coverage_sufficient=coverage.coverage_sufficient,
            constraint_match=constraint_match,
        )

    @classmethod
    def _capability_coverage(
        cls,
        user_input: str,
        capability_summary: dict[str, Any],
        *,
        required_capability_areas: list[str] | None = None,
    ) -> CapabilityCoverage:
        required = [
            _normalize_capability_area(item)
            for item in (required_capability_areas or [])
            if _normalize_capability_area(item)
        ]
        covered = cls._covered_capability_areas(capability_summary)
        missing = [area for area in required if area not in covered]
        if not required:
            return CapabilityCoverage(
                required_capability_areas=[],
                covered_capability_areas=covered,
                missing_capability_areas=[],
                coverage_sufficient=True,
                coverage_reason="No multi-area coverage requirement inferred.",
            )
        return CapabilityCoverage(
            required_capability_areas=required,
            covered_capability_areas=[area for area in required if area in covered],
            missing_capability_areas=missing,
            coverage_sufficient=not missing,
            coverage_reason=(
                "Candidate covers all inferred capability areas."
                if not missing
                else "Candidate is missing capability areas: " + ", ".join(missing)
            ),
        )

    @staticmethod
    def _required_capability_areas(text: str) -> list[str]:
        return []

    @staticmethod
    def _covered_capability_areas(capability_summary: dict[str, Any]) -> list[str]:
        return sorted(NaturalLanguageRoutingService._declared_capability_areas(capability_summary))

    @staticmethod
    def _declared_capability_areas(capability_summary: dict[str, Any]) -> set[str]:
        metadata = capability_summary.get("metadata") if isinstance(capability_summary, dict) else {}
        metadata = metadata if isinstance(metadata, dict) else {}
        raw_groups = [
            capability_summary.get("tags") if isinstance(capability_summary, dict) else [],
            capability_summary.get("required_inputs") if isinstance(capability_summary, dict) else [],
            metadata.get("domains") or metadata.get("domain") or [],
            metadata.get("resources") or metadata.get("resource") or [],
            metadata.get("intents") or metadata.get("intent") or [],
            metadata.get("capability_areas") or [],
        ]
        areas: set[str] = set()
        dimensions: list[list[str]] = []
        for group in raw_groups:
            values = group if isinstance(group, list) else [group]
            normalized = [_normalize_capability_area(item) for item in values]
            normalized = [item for item in normalized if item]
            if normalized:
                dimensions.append(normalized)
                areas.update(normalized)
        if len(dimensions) >= 2:
            for left in dimensions[0]:
                for right in dimensions[1]:
                    areas.add(f"{left}_{right}")
        refs = capability_summary.get("first_level_refs") if isinstance(capability_summary, dict) else []
        if isinstance(refs, list):
            for ref in refs:
                if not isinstance(ref, dict):
                    continue
                left = _normalize_capability_area(ref.get("platform"))
                right = _normalize_capability_area(ref.get("category"))
                if left:
                    areas.add(left)
                if right:
                    areas.add(right)
                if left and right:
                    areas.add(f"{left}_{right}")
                areas.update(NaturalLanguageRoutingService._declared_capability_areas(ref))
        return areas

    @staticmethod
    def _provider_from_capability(capability_summary: dict[str, Any]) -> str:
        for ref in capability_summary.get("first_level_refs") or []:
            for key in ("provider", "source_type", "platform", "category"):
                value = str(ref.get(key) or "").strip()
                if value:
                    return value
        return "unknown"

    @staticmethod
    def _why_suitable(definition: SecondLevelSkillDefinition, reasons: list[str]) -> str:
        base = definition.user_goal or definition.description or definition.name
        return f"{base} {' '.join(reasons[:2])}".strip()

    @staticmethod
    async def _maybe_await(value: Any) -> Any:
        if inspect.isawaitable(value):
            return await value
        return value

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

    @staticmethod
    def _default_list_skill_manifests(**filters: Any) -> list[Any]:
        from modules.skill_lifecycle.public_api import list_skill_manifests

        return list_skill_manifests(**filters)

    @staticmethod
    def _default_list_personal_assets(user_id: str) -> PersonalAssetListResult | PersonalAssetFailure:
        from modules.personal_space.public_api import list_second_level_skill_assets

        return list_second_level_skill_assets(user_id)

    @staticmethod
    def _default_load_second_level_skill(second_level_skill_id: str) -> SecondLevelSkillDefinition:
        from modules.skill_lifecycle.skill_registry import second_level_skill_service

        return second_level_skill_service.load(second_level_skill_id)

    @staticmethod
    async def _default_auto_compose_second_level_skill(
        request: SecondLevelAutoCompositionRequest,
    ) -> SecondLevelAutoCompositionResult | SecondLevelAutoCompositionFailure:
        from modules.skill_lifecycle.public_api import auto_compose_second_level_skill

        return await auto_compose_second_level_skill(request)

    @staticmethod
    def _step(
        stage: NaturalLanguageRouteStage,
        status: NaturalLanguageRouteExplanationStatus,
        reason: str,
        metadata: dict[str, Any] | None = None,
    ) -> NaturalLanguageRouteExplanationStep:
        return NaturalLanguageRouteExplanationStep(
            stage=stage,
            status=status,
            reason=reason,
            metadata=metadata or {},
        )

    @staticmethod
    def _failure(
        stage: NaturalLanguageRouteFailureStage,
        error_code: str,
        message: str,
        details: dict[str, Any],
        explanation: list[NaturalLanguageRouteExplanationStep],
        *,
        recoverable: bool,
    ) -> NaturalLanguageRouteFailure:
        return NaturalLanguageRouteFailure(
            stage=stage,
            error_code=error_code,
            message=message,
            details=details,
            recoverable=recoverable,
            explanation=explanation,
        )

    @staticmethod
    def _validation_inputs_from_text(text: str) -> dict[str, Any]:
        return {"query": text}

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return (str(exc) or exc.__class__.__name__)[:500]


def _normalize_capability_area(value: Any) -> str:
    normalized = re.sub(r"[^a-z0-9_\u4e00-\u9fff]+", "_", str(value or "").lower()).strip("_")
    normalized = re.sub(r"_+", "_", normalized)
    return normalized


natural_language_routing_service = NaturalLanguageRoutingService()
