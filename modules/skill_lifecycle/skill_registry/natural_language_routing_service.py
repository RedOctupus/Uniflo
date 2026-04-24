from __future__ import annotations

import inspect
import json
import re
from pathlib import Path
from typing import Any, Awaitable, Callable, Iterable, Optional

from pydantic import ValidationError

from shared.config.backend_config import PROJECT_ROOT
from shared.schemas.natural_language_routing import (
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
    SecondLevelAutoCompositionRequest,
    SecondLevelAutoCompositionResult,
)
from shared.schemas.second_level_skill import (
    SecondLevelSkillDefinition,
    SecondLevelSkillStatus,
)


ListPersonalAssets = Callable[[str], PersonalAssetListResult | PersonalAssetFailure]
LoadSecondLevelSkill = Callable[[str], SecondLevelSkillDefinition]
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
        second_level_root: Path | None = None,
    ) -> None:
        self.list_personal_assets = list_personal_assets or self._default_list_personal_assets
        self.load_second_level_skill = load_second_level_skill or self._default_load_second_level_skill
        self.auto_compose_second_level_skill = (
            auto_compose_second_level_skill
            or self._default_auto_compose_second_level_skill
        )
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

        route_type, reason = self._classify(payload.user_input)
        explanation.append(
            self._step(
                NaturalLanguageRouteStage.CLASSIFICATION,
                NaturalLanguageRouteExplanationStatus.COMPLETED,
                reason,
                {"route_type": route_type.value},
            )
        )

        if route_type == NaturalLanguageRouteType.CHAT_ONLY:
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.ROUTED,
                route_type=route_type,
                next_action=NaturalLanguageNextAction.CHAT_ONLY,
                classification_reason=reason,
                explanation=explanation,
            )

        if route_type == NaturalLanguageRouteType.FIRST_LEVEL_ROUTE:
            return NaturalLanguageRouteResult(
                status=NaturalLanguageRouteStatus.ROUTED,
                route_type=route_type,
                next_action=NaturalLanguageNextAction.FIRST_LEVEL_CANDIDATE,
                classification_reason=reason,
                first_level_query=payload.user_input,
                explanation=explanation,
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
            )

        candidates = self._search_candidates(payload, explanation)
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
            )

        return await self._fallback_auto_compose(payload, reason, explanation)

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
            "workflow", "reusable", "repeat", "weekly", "daily", "pipeline",
            "summarize", "report", "decision", "automate",
        ]
        vague_terms = ["帮我处理", "弄一下", "搞一下", "handle this", "do this"]
        chat_terms = [
            "你好", "您好", "谢谢", "你是谁", "今天怎么样", "hello", "hi ",
            "thanks", "thank you", "how are you",
        ]

        if any(term in compact for term in vague_terms):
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

    def _search_candidates(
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
                candidate = self._candidate_from_asset(asset, payload)
                if candidate is None:
                    stale_assets += 1
                    continue
                personal_count += 1
                if candidate.score >= payload.min_candidate_score:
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
                candidate = self._candidate_from_definition(definition, payload)
                if candidate.score < payload.min_candidate_score:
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

    def _candidate_from_asset(
        self,
        asset: PersonalSpaceSecondLevelSkillAsset,
        payload: NaturalLanguageRouteRequest,
    ) -> SecondLevelRouteCandidate | None:
        try:
            definition = self.load_second_level_skill(asset.source_second_level_skill_id)
        except Exception:
            return None
        candidate = self._candidate_from_definition(
            definition,
            payload,
            source=SecondLevelCandidateSource.PERSONAL_SPACE_ASSET,
            asset=asset,
        )
        candidate.score = min(1.0, candidate.score + 0.08)
        candidate.match_reasons.append("Matched a user-owned personal-space asset.")
        return candidate

    def _candidate_from_definition(
        self,
        definition: SecondLevelSkillDefinition,
        payload: NaturalLanguageRouteRequest,
        *,
        source: SecondLevelCandidateSource = SecondLevelCandidateSource.LOCAL_SECOND_LEVEL_DEFINITION,
        asset: PersonalSpaceSecondLevelSkillAsset | None = None,
    ) -> SecondLevelRouteCandidate:
        score, reasons = self._score(payload.user_input, definition, asset)
        required_inputs = list(definition.input_contract.required)
        return SecondLevelRouteCandidate(
            candidate_id=asset.asset_id if asset else definition.second_level_skill_id,
            source=source,
            score=score,
            match_reasons=reasons,
            why_suitable=self._why_suitable(definition, reasons),
            required_inputs=required_inputs,
            capability_summary=self._capability_summary(definition, asset),
            input_output_summary=self._input_output_summary(definition),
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
    ) -> NaturalLanguageRouteResult | NaturalLanguageRouteFailure:
        request = SecondLevelAutoCompositionRequest(
            user_need=payload.user_input,
            user_id=payload.user_id,
            validation_inputs=payload.auto_compose_validation_inputs
            or {"query": payload.user_input},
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
            return self._failure(
                NaturalLanguageRouteFailureStage.AUTO_COMPOSE_FALLBACK_FAILED,
                result.error_code,
                result.message,
                {"stage": result.stage.value, "details": result.details},
                explanation,
                recoverable=result.recoverable,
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
            input_output_summary=self._input_output_summary(definition),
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

    @staticmethod
    def _input_output_summary(definition: SecondLevelSkillDefinition) -> dict[str, Any]:
        return {
            "required_inputs": list(definition.input_contract.required),
            "input_schema_summary": definition.input_contract.schema_summary,
            "output_schema": definition.output_contract.schema_,
            "output_summary": definition.output_contract.summary,
        }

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
    def _safe_error(exc: Exception) -> str:
        return (str(exc) or exc.__class__.__name__)[:500]


natural_language_routing_service = NaturalLanguageRoutingService()

