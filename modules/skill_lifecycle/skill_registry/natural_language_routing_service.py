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
    FirstLevelCompositionNeed,
    SecondLevelAutoCompositionFailure,
    SecondLevelAutoCompositionFailureStage,
    SecondLevelAutoCompositionRequest,
    SecondLevelAutoCompositionResult,
    SecondLevelAutoCompositionStage,
    SecondLevelCompositionExplanationStatus,
    SecondLevelCompositionExplanationStep,
    SecondLevelCompositionPlan,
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

        candidates = await self._search_candidates(payload, explanation)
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
            relaxed_candidates = await self._search_candidates(relaxed_payload, explanation)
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

        if self._is_unsupported_non_tourism_complex(payload.user_input):
            explanation.append(
                self._step(
                    NaturalLanguageRouteStage.AUTO_COMPOSE_FALLBACK,
                    NaturalLanguageRouteExplanationStatus.FAILED,
                    "Current first-level capability ecosystem lacks a suitable non-tourism complex provider.",
                    {"user_input_category": "non_tourism_complex"},
                )
            )
            failure = self._unsupported_non_tourism_auto_compose_failure(payload.user_input)
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.FAILED,
                route_type=NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
                next_action=NaturalLanguageNextAction.FAILED,
                classification_reason=failure.message,
                fallback_result=failure,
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
        deterministic_type, deterministic_reason = self._classify(payload.user_input)
        fallback = NaturalLanguageClassificationDecision(
            route_type=deterministic_type,
            confidence=0.55,
            reason=deterministic_reason,
            candidate_need_summary=payload.user_input[:240],
            suggested_required_inputs=["query"] if deterministic_type != NaturalLanguageRouteType.CHAT_ONLY else [],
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
        if (
            deterministic_type == NaturalLanguageRouteType.CLARIFICATION_REQUIRED
            and decision.route_type != NaturalLanguageRouteType.CLARIFICATION_REQUIRED
        ):
            return fallback.model_copy(
                update={
                    "classifier_source": NaturalLanguageClassifierSource.FALLBACK,
                    "fallback_reason": "deterministic_clarification_required_for_underspecified_input",
                }
            )
        if (
            decision.route_type == NaturalLanguageRouteType.CHAT_ONLY
            and deterministic_type in {
                NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
                NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
            }
        ):
            return fallback.model_copy(
                update={
                    "classifier_source": NaturalLanguageClassifierSource.FALLBACK,
                    "fallback_reason": "llm_chat_decision_conflicted_with_task_signal",
                }
            )
        if (
            decision.route_type == NaturalLanguageRouteType.CLARIFICATION_REQUIRED
            and deterministic_type == NaturalLanguageRouteType.SECOND_LEVEL_ROUTE
            and not decision.whether_first_level_is_enough
            and not decision.suggested_required_inputs
        ):
            return fallback.model_copy(
                update={
                    "classifier_source": NaturalLanguageClassifierSource.FALLBACK,
                    "fallback_reason": "llm_clarified_existing_capability_gap_for_clear_reusable_task",
                }
            )
        correction = self._first_level_sufficiency_correction(
            decision=decision,
            payload=payload,
            capability_context=capability_context,
        )
        if correction is not None:
            return correction
        return decision.model_copy(update={"classifier_source": NaturalLanguageClassifierSource.LLM})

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
        if not self._looks_like_one_shot_first_level_request(payload.user_input):
            return None
        candidate = self._sufficient_first_level_capability(
            payload.user_input, capability_context.first_level_skills
        )
        if candidate is None:
            return None
        return decision.model_copy(
            update={
                "route_type": NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
                "confidence": max(0.65, min(decision.confidence, 0.85)),
                "reason": (
                    "Corrected to first-level route because one local first-level capability "
                    "is sufficient for this one-shot retrieval request."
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

    @staticmethod
    def _looks_like_one_shot_first_level_request(text: str) -> bool:
        compact = re.sub(r"\s+", "", (text or "").lower())
        if not compact:
            return False
        multi_step_markers = [
            "可复用", "复用", "保存", "每天", "每周", "定时", "触发", "自动",
            "多步", "组合", "流程", "工作流", "完整行程", "排行程", "行程",
            "计划书", "报告", "会议筹备", "发布会", "供应商比价", "任务分工",
            "workflow", "reusable", "repeat", "schedule", "automate", "pipeline",
            "report", "itinerary", "multi-step",
        ]
        if any(marker in compact for marker in multi_step_markers):
            return False
        retrieval_markers = [
            "找", "搜索", "查", "查询", "推荐", "附近", "适合", "吃饭", "玩的地方",
            "餐厅", "景点", "天气", "酒店", "门票", "search", "find", "lookup",
            "recommend", "nearby", "weather", "restaurant", "attraction",
        ]
        return any(marker in compact for marker in retrieval_markers)

    @staticmethod
    def _sufficient_first_level_capability(
        text: str, capabilities: list[CapabilitySummary]
    ) -> CapabilitySummary | None:
        requested = _first_level_semantic_terms(text)
        if not requested:
            return None
        best: tuple[int, CapabilitySummary] | None = None
        for capability in capabilities:
            terms = _capability_semantic_terms(capability)
            score = len(requested & terms)
            if requested & {"food", "attraction", "leisure"} and {
                "local_life",
                "travel",
            } & terms:
                score += 1
            if requested & {"weather", "forecast"} and {"weather", "forecast"} & terms:
                score += 1
            if score <= 0:
                continue
            if best is None or score > best[0]:
                best = (score, capability)
        if best is None:
            return None
        required_score = 2 if len(requested) >= 2 else 1
        return best[1] if best[0] >= required_score else None

    def _classify(self, text: str) -> tuple[NaturalLanguageRouteType, str]:
        normalized = text.strip().lower()
        compact = re.sub(r"\s+", "", normalized)
        if len(compact) <= 3:
            return (
                NaturalLanguageRouteType.CLARIFICATION_REQUIRED,
                "Input is too short to determine a concrete task.",
            )

        task_terms = [
            "天气", "查询", "查一下", "搜索", "search", "weather", "forecast",
            "酒店", "餐厅", "门票", "旅游", "travel", "hotel",
        ]
        complex_terms = [
            "可复用", "复用", "流程", "每周", "每天", "定期", "多步", "组合",
            "自动", "整理", "汇总", "总结", "决策", "保存", "生成报告",
            "完整行程", "完整方案", "风险清单", "待确认事项", "跟进任务", "议程",
            "路线", "行程", "安排一个完整", "排行程", "吃住玩", "玩两天",
            "workflow", "reusable", "repeat", "weekly", "daily", "pipeline",
            "summarize", "report", "decision", "automate",
        ]
        concrete_terms = task_terms + complex_terms + [
            "下周末",
            "孩子",
            "带一个",
            "产品发布会",
            "会议准备",
            "任务分工",
            "后续跟进",
        ]
        vague_terms = [
            "帮我处理",
            "帮我安排一下",
            "帮我准备一下这个事情",
            "帮我准备一下",
            "弄一下",
            "搞一下",
            "handle this",
            "do this",
        ]
        chat_terms = [
            "你好", "您好", "谢谢", "你是谁", "今天怎么样", "hello", "hi ",
            "thanks", "thank you", "how are you",
        ]

        if any(term in compact for term in vague_terms) and not any(
            term in compact for term in concrete_terms
        ):
            return (
                NaturalLanguageRouteType.CLARIFICATION_REQUIRED,
                "Input describes assistance but not the concrete task or output.",
            )
        if any(term in compact for term in complex_terms):
            return (
                NaturalLanguageRouteType.SECOND_LEVEL_ROUTE,
                "Input implies a complex or reusable task that may use a second-level skill.",
            )
        if any(term in compact for term in task_terms):
            return (
                NaturalLanguageRouteType.FIRST_LEVEL_ROUTE,
                "Input appears satisfiable by a simple first-level skill route.",
            )
        if any(term in normalized for term in chat_terms):
            return (
                NaturalLanguageRouteType.CHAT_ONLY,
                "Input is conversational and does not require skill routing.",
            )
        if len(self._tokens(normalized)) < 3:
            return (
                NaturalLanguageRouteType.CLARIFICATION_REQUIRED,
                "Input lacks enough task detail for route selection.",
            )
        return (
            NaturalLanguageRouteType.CHAT_ONLY,
            "Input does not contain a concrete skill-oriented task signal.",
        )

    async def _search_candidates(
        self,
        payload: NaturalLanguageRouteRequest,
        explanation: list[NaturalLanguageRouteExplanationStep],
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
                candidate = await self._candidate_from_asset(asset, payload)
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
                candidate = await self._candidate_from_definition(definition, payload)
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
    ) -> SecondLevelRouteCandidate:
        score, reasons = self._score(payload.user_input, definition, asset)
        required_inputs = list(definition.input_contract.required)
        capability = self._capability_summary(definition, asset)
        coverage = self._capability_coverage(payload.user_input, capability)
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
                payload.user_input, self._capability_summary(definition, None)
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
                    payload.user_input, self._capability_summary(definition, None)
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
        for phrase in ["天气", "weather", "forecast", "出行", "travel", "决策", "decision"]:
            if phrase in lower_query and phrase in lower_metadata:
                score += 0.1
                reasons.append(f"Capability area matches `{phrase}`.")
                break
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
                {
                    "skill_id": ref.skill_id,
                    "name": ref.name,
                    "platform": ref.platform,
                    "category": ref.category,
                    "source_type": ref.source_type,
                }
                for ref in definition.first_level_skill_refs
            ],
        }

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
        cls, user_input: str, capability_summary: dict[str, Any]
    ) -> CapabilityCoverage:
        required = cls._required_capability_areas(user_input)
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
        value = (text or "").lower()
        areas: list[str] = []
        local_terms = [
            "酒店", "住宿", "住得", "餐饮", "餐厅", "吃饭", "美食", "景点",
            "门票", "想看看", "本地生活",
            "travel", "hotel", "restaurant", "attraction", "ticket",
        ]
        weather_terms = ["天气", "气温", "降雨", "weather", "forecast"]
        route_terms = ["路线", "行程", "安排", "每天", "两天", "规划", "itinerary", "route", "plan"]
        if any(term in value for term in local_terms):
            areas.append("local_life_travel_data")
        if any(term in value for term in weather_terms):
            areas.append("weather_forecast")
        if any(term in value for term in route_terms):
            areas.append("itinerary_route_planning")
        if ("反复" in value or "复用" in value or "reusable" in value) and len(areas) == 1:
            areas.append("itinerary_route_planning")
        return list(dict.fromkeys(areas))

    @staticmethod
    def _covered_capability_areas(capability_summary: dict[str, Any]) -> list[str]:
        text = json.dumps(capability_summary, ensure_ascii=False).lower()
        areas: list[str] = []
        if any(
            term in text
            for term in [
                "local_life", "meituan", "travel", "hotel", "food", "餐厅",
                "attraction", "ticket", "景点", "门票", "住宿",
            ]
        ):
            areas.append("local_life_travel_data")
        if any(term in text for term in ["weather", "forecast", "open_meteo", "天气"]):
            areas.append("weather_forecast")
        if any(
            term in text
            for term in ["itinerary", "route", "planning", "行程", "路线", "安排"]
        ):
            areas.append("itinerary_route_planning")
        return list(dict.fromkeys(areas))

    @staticmethod
    def _provider_from_capability(capability_summary: dict[str, Any]) -> str:
        for ref in capability_summary.get("first_level_refs") or []:
            haystack = " ".join(
                str(ref.get(key, ""))
                for key in ["skill_id", "name", "platform", "category", "source_type"]
            ).lower()
            if "open_meteo" in haystack or "open-meteo" in haystack:
                return "open_meteo"
            if "mock" in haystack or "demo" in haystack:
                return "mock"
            if ref.get("platform") == "weather" and ref.get("category") == "forecast":
                return "open_meteo"
            source_type = str(ref.get("source_type") or "")
            if source_type:
                return source_type
        return "unknown"

    @staticmethod
    def _is_unsupported_non_tourism_complex(text: str) -> bool:
        value = (text or "").lower()
        non_tourism_terms = [
            "产品发布会",
            "发布会",
            "会议准备",
            "任务分工",
            "后续跟进",
            "项目计划",
            "project kickoff",
            "product launch",
            "meeting prep",
        ]
        tourism_terms = [
            "旅游",
            "旅行",
            "玩两天",
            "天气",
            "酒店",
            "餐厅",
            "景点",
            "行程",
            "travel",
            "hotel",
            "weather",
        ]
        return any(term in value for term in non_tourism_terms) and not any(
            term in value for term in tourism_terms
        )

    @staticmethod
    def _unsupported_non_tourism_auto_compose_failure(
        user_input: str,
    ) -> SecondLevelAutoCompositionFailure:
        need = FirstLevelCompositionNeed(
            query=user_input,
            platform="business_ops",
            category="planning",
            reason="Non-tourism planning requires first-level capabilities that are not currently available.",
            verification_inputs={"query": user_input},
        )
        plan = SecondLevelCompositionPlan(
            name="缺能力复杂任务候选",
            description="当前缺少可运行的非旅游复杂任务一级能力。",
            user_goal=user_input,
            intent="non_tourism_complex_planning",
            rationale="Missing runnable first-level capability for this non-tourism complex planning request.",
            first_level_needs=[need],
        )
        explanation = [
            SecondLevelCompositionExplanationStep(
                stage=SecondLevelAutoCompositionStage.FIRST_LEVEL_ACQUISITION,
                status=SecondLevelCompositionExplanationStatus.FAILED,
                reason="No suitable real first-level capability is available for this non-tourism complex task.",
                metadata={
                    "query": user_input,
                    "required_capability_area": "business_ops_planning",
                    "missing_capability_area": "business_ops_planning",
                    "recoverable_pending_supported": True,
                },
            )
        ]
        return SecondLevelAutoCompositionFailure(
            stage=SecondLevelAutoCompositionFailureStage.FIRST_LEVEL_ACQUISITION_FAILED,
            error_code="FIRST_LEVEL_ACQUISITION_FAILED",
            message="No suitable real first-level capability is available for this non-tourism complex task.",
            details={
                "reason": "missing_non_tourism_first_level_capability",
                "query": user_input,
                "required_capability_areas": ["business_ops_planning"],
                "covered_capability_areas": [],
                "missing_capability_areas": ["business_ops_planning"],
                "can_continue_remote_search": True,
                "can_continue_degraded": False,
                "choices": ["continue_remote_search", "continue_degraded", "cancel"],
            },
            recoverable=True,
            plan=plan,
            acquisition_results=[],
            explanation=explanation,
        )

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
        values: dict[str, Any] = {"query": text}
        date_match = re.search(
            r"((?:20\d{2}年)?\d{1,2}月\d{1,2}日)\s*(?:到|至|—|-|~)\s*((?:20\d{2}年)?\d{1,2}月\d{1,2}日)",
            text or "",
        )
        if date_match:
            date_range = f"{date_match.group(1)}到{date_match.group(2)}"
            values["trip_dates"] = date_range
            values["travel_dates"] = date_range
            values["date_range"] = date_range
            values["dates"] = date_range
        elif "下周末" in text:
            values["trip_dates"] = "下周末"
            values["date_range"] = "下周末"
        elif "周末" in text:
            values["trip_dates"] = "周末"
            values["date_range"] = "周末"
        elif any(term in text for term in ["两天", "2天", "二天"]):
            values["trip_dates"] = values.get("trip_dates", "两天")
            values["date_range"] = values.get("date_range", "两天")
        city_match = re.search(
            r"(?:去|到|在)([\u4e00-\u9fff]{2,8})(?:玩|旅游|旅行|出差|行程|会议|活动|门票|酒店|天气)",
            text or "",
        ) or re.search(
            r"(?:安排|更新这个)([\u4e00-\u9fff]{2,8})(?:行程|会议|活动|门票|酒店|天气)",
            text or "",
        )
        if city_match:
            values["city"] = city_match.group(1)
            values["destination"] = city_match.group(1)
            values["location"] = city_match.group(1)
        travelers_match = re.search(
            r"(两个大人一个孩子|两个大人.*?一个孩子|一大一小|一家三口|一个孩子|带孩子|\d+\s*个?大人\s*\d+\s*个?孩子|\d+\s*个?孩子)",
            text or "",
        )
        if travelers_match:
            values["travelers"] = travelers_match.group(1)
            values["people"] = travelers_match.group(1)
            values["party"] = travelers_match.group(1)
        return values

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return (str(exc) or exc.__class__.__name__)[:500]


def _first_level_semantic_terms(text: str) -> set[str]:
    compact = re.sub(r"\s+", "", (text or "").lower())
    terms: set[str] = set()
    groups = {
        "food": ["吃饭", "餐厅", "美食", "饭店", "restaurant", "food", "dining"],
        "attraction": ["景点", "门票", "玩的地方", "游玩", "附近玩", "attraction", "ticket"],
        "leisure": ["休闲", "亲子", "孩子", "family", "kid", "child-friendly"],
        "hotel": ["酒店", "住宿", "hotel", "lodging"],
        "weather": ["天气", "weather"],
        "forecast": ["预报", "forecast"],
        "local_life": ["附近", "本地", "local", "nearby"],
        "travel": ["旅游", "旅行", "travel"],
    }
    for term, aliases in groups.items():
        if any(alias in compact for alias in aliases):
            terms.add(term)
    return terms


def _capability_semantic_terms(capability: CapabilitySummary) -> set[str]:
    chunks = [
        capability.name,
        capability.description,
        capability.user_goal,
        capability.intent,
        " ".join(capability.tags),
        str((capability.metadata or {}).get("platform") or ""),
        str((capability.metadata or {}).get("category") or ""),
        " ".join(str(item) for item in (capability.metadata or {}).get("resources") or []),
        " ".join(str(item) for item in (capability.metadata or {}).get("intents") or []),
    ]
    text = " ".join(chunks).lower()
    terms: set[str] = set()
    for raw in re.split(r"[^a-z0-9_\u4e00-\u9fff]+", text):
        if raw:
            terms.add(raw)
    if {"food", "restaurant", "餐厅", "美食"} & terms:
        terms.add("food")
    if {"attraction", "ticket", "景点", "门票"} & terms:
        terms.add("attraction")
    if {"leisure", "亲子", "family"} & terms:
        terms.add("leisure")
    if {"hotel", "lodging", "住宿", "酒店"} & terms:
        terms.add("hotel")
    if {"local_life", "local", "nearby", "本地"} & terms:
        terms.add("local_life")
    if {"travel", "tourism", "旅行", "旅游"} & terms:
        terms.add("travel")
    if {"weather", "forecast", "天气", "预报"} & terms:
        terms.update({"weather", "forecast"})
    return terms


natural_language_routing_service = NaturalLanguageRoutingService()
