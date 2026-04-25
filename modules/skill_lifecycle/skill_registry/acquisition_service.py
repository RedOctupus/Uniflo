from __future__ import annotations

import json
import os
import re
from typing import Any, Iterable

from pydantic import ValidationError

from modules.business_logic.services.normalize import NormalizeService
from modules.skill_lifecycle.skill_registry.creation_service import (
    SkillCreationService,
    skill_creation_service,
)
from modules.skill_lifecycle.skill_registry.registry import LocalSkillLibrary, skill_library
from modules.skill_lifecycle.skill_registry.sources.local import LocalSkillSource
from modules.skill_lifecycle.skill_registry.sources.manager import (
    SkillSourceManager,
    skill_source_manager,
)
from modules.skill_lifecycle.skill_registry.usability import SkillUsabilityVerifier
from modules.orchestration.skill_runtime.llm_agent_policy import policy_service
from shared.schemas.llm_agent_policy import PolicyContext, PolicyRisk, PolicyTask
from shared.schemas.skill_acquisition import (
    PendingRemoteCandidate,
    SkillAcquisitionDependencyConfirmation,
    SkillAcquisitionExplanationStep,
    SkillAcquisitionNeed,
    SkillAcquisitionRemoteConfirmation,
    SkillAcquisitionRequest,
    SkillAcquisitionResult,
    SkillAcquisitionStage,
    SkillAcquisitionStatus,
)
from shared.schemas.skill_creation import SkillCreationFailure, SkillCreationRequest
from shared.schemas.skill_source import (
    InspectResultSchema,
    SearchResultItem,
    SearchResultSchema,
    SkillSourceState,
    SkillSourceType,
)


class SkillAcquisitionNeedInterpreter:
    async def interpret(self, request: SkillAcquisitionRequest) -> SkillAcquisitionNeed:
        llm_need = await self._try_llm(request)
        if llm_need is not None:
            return llm_need
        return self._rule_fallback(request)

    async def _try_llm(
        self, request: SkillAcquisitionRequest
    ) -> SkillAcquisitionNeed | None:
        if os.getenv("OPENUNIFLO_SKILL_ACQUISITION_USE_LLM", "").lower() not in {
            "1",
            "true",
            "yes",
            "on",
        }:
            return None

        try:
            from shared.config.backend_config import config

            llm_config = config.llm.get("default")
            if not llm_config or not getattr(llm_config, "api_key", ""):
                return None
            from modules.orchestration.runtime.llm_impl import LLM

            prompt = (
                "Extract only first-level skill acquisition hints from this user need. "
                "Return compact JSON with keys normalized_query, platform, category, "
                "search_terms, constraints, confidence. Do not create a plan.\n"
                f"Need: {request.query}"
            )
            raw = await LLM().ask(
                [{"role": "user", "content": prompt}],
                stream=False,
                temperature=0,
            )
            data = self._json_object(raw)
            if not data:
                return None
            fallback = self._rule_fallback(request)
            normalized_query = str(data.get("normalized_query") or request.query).strip()
            platform = (
                request.platform
                or self._str_or_none(data.get("platform"))
                or fallback.platform
            )
            if (
                not request.platform
                and fallback.platform
                and platform
                and platform not in fallback.search_terms
            ):
                platform = fallback.platform
            category = (
                request.category
                or self._str_or_none(data.get("category"))
                or fallback.category
            )
            if (
                not request.category
                and fallback.category
                and category
                and fallback.platform
                and platform == fallback.platform
                and category not in fallback.search_terms
            ):
                category = fallback.category
            search_terms = self._terms(
                [
                    *fallback.search_terms,
                    normalized_query,
                    *(data.get("search_terms") or []),
                    platform or "",
                    category or "",
                    request.query,
                ]
            )
            return SkillAcquisitionNeed(
                original_query=request.query,
                normalized_query=normalized_query or request.query,
                search_terms=search_terms,
                platform=platform,
                category=category,
                constraints=self._constraints(data.get("constraints")),
                interpreter="llm",
                confidence=float(data.get("confidence") or 0.6),
            )
        except Exception:
            return None

    def _rule_fallback(self, request: SkillAcquisitionRequest) -> SkillAcquisitionNeed:
        semantics = NormalizeService.normalize_task_semantics(request.query)
        domain = semantics.get("domain") if isinstance(semantics, dict) else None
        resource_needs = semantics.get("resource_needs", []) if isinstance(semantics, dict) else []
        platform = request.platform or (domain if domain and domain != "general" else None)
        category = request.category or (resource_needs[0] if resource_needs else None)
        normalized_bits = [bit for bit in [platform, category] if bit]
        normalized_query = " ".join(normalized_bits) or request.query
        search_terms = self._terms(
            [
                normalized_query,
                *(resource_needs if isinstance(resource_needs, list) else []),
                platform or "",
                category or "",
                request.query,
            ]
        )
        return SkillAcquisitionNeed(
            original_query=request.query,
            normalized_query=normalized_query,
            search_terms=search_terms,
            platform=platform,
            category=category,
            constraints=semantics.get("constraints", {}) if isinstance(semantics, dict) else {},
            interpreter="rule_fallback",
            confidence=0.6 if platform or category else 0.2,
        )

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
    def _str_or_none(value: Any) -> str | None:
        if value is None:
            return None
        text = str(value).strip()
        if text.lower() in {"none", "null", "unknown", "n/a", "not specified"}:
            return None
        return text or None

    @staticmethod
    def _constraints(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return value
        if value in (None, ""):
            return {}
        return {"summary": str(value)[:240]}

    @staticmethod
    def _terms(values: Iterable[Any]) -> list[str]:
        terms: list[str] = []
        for value in values:
            if not value:
                continue
            if isinstance(value, (list, tuple, set)):
                nested = SkillAcquisitionNeedInterpreter._terms(value)
                for item in nested:
                    if item not in terms:
                        terms.append(item)
                continue
            term = str(value).strip()
            if term and term not in terms:
                terms.append(term)
        return terms[:8]


class SkillAcquisitionService:
    def __init__(
        self,
        *,
        library: LocalSkillLibrary | None = None,
        local_source: LocalSkillSource | None = None,
        source_manager: SkillSourceManager | None = None,
        creation_service: SkillCreationService | None = None,
        usability_verifier: SkillUsabilityVerifier | None = None,
        need_interpreter: SkillAcquisitionNeedInterpreter | None = None,
    ) -> None:
        self.library = library or skill_library
        self.local_source = local_source or LocalSkillSource(self.library)
        self.source_manager = source_manager or skill_source_manager
        self.creation_service = creation_service or skill_creation_service
        self.usability_verifier = usability_verifier or SkillUsabilityVerifier()
        self.need_interpreter = need_interpreter or SkillAcquisitionNeedInterpreter()

    async def acquire_first_level_skill(
        self, request: SkillAcquisitionRequest | dict[str, Any]
    ) -> SkillAcquisitionResult:
        explanation: list[SkillAcquisitionExplanationStep] = []
        try:
            payload = (
                request
                if isinstance(request, SkillAcquisitionRequest)
                else SkillAcquisitionRequest(**request)
            )
        except (ValidationError, ValueError) as exc:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Acquisition request is invalid.",
                    blocked_reason=str(exc),
                )
            )
            return self._failed(explanation, "Acquisition request is invalid.")

        need = await self.need_interpreter.interpret(payload)

        if payload.dependency_confirmation != SkillAcquisitionDependencyConfirmation.NONE:
            result = await self._handle_dependency_confirmation(payload, need, explanation)
            if result is not None:
                return result
            return await self._finish_with_create_or_failure(payload, need, explanation)

        if payload.remote_confirmation != SkillAcquisitionRemoteConfirmation.NONE:
            result = await self._handle_remote_confirmation(payload, need, explanation)
            if result is not None:
                return result
            return await self._finish_with_create_or_failure(payload, need, explanation)

        if payload.allow_local_search:
            local_result = await self._try_local(payload, need, explanation)
            if local_result is not None:
                return local_result
        else:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.LOCAL_DISABLED,
                    "Local first-level search is disabled by request.",
                    source_type=SkillSourceType.LOCAL,
                )
            )

        if payload.allow_remote_search:
            remote_result = await self._try_remote(payload, need, explanation)
            if remote_result is not None:
                return remote_result
        else:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.REMOTE_DISABLED,
                    "Remote first-level search is disabled by request.",
                )
            )

        return await self._finish_with_create_or_failure(payload, need, explanation)

    async def _finish_with_create_or_failure(
        self,
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
        explanation: list[SkillAcquisitionExplanationStep],
    ) -> SkillAcquisitionResult:
        if request.allow_create_fallback:
            create_result = await self._try_create_fallback(request, need, explanation)
            if create_result is not None:
                return create_result
        else:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.CREATE_DISABLED,
                    "Controlled local creation fallback is disabled by request.",
                    source_type=SkillSourceType.LOCAL_FACTORY,
                )
            )

        if not any(step.stage == SkillAcquisitionStage.FAILURE for step in explanation):
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "No enabled acquisition path produced a runnable first-level skill.",
                    blocked_reason="enabled paths exhausted",
                )
            )
        return self._failed(explanation, "No first-level skill could be acquired.")

    async def _try_local(
        self,
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
        explanation: list[SkillAcquisitionExplanationStep],
    ) -> SkillAcquisitionResult | None:
        try:
            search_result = await self._search_local(request, need)
        except Exception as exc:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Local search failed.",
                    source_type=SkillSourceType.LOCAL,
                    blocked_reason=self._safe_error(exc),
                )
            )
            return None

        candidates = self._matching_items(search_result.items, request, need, runnable=True)
        if candidates:
            item = candidates[0]
            manifest = self.library.get_manifest(item.source_ref)
            explanation.append(
                self._step(
                    SkillAcquisitionStage.LOCAL_HIT,
                    "Found runnable local first-level skill for the natural-language need.",
                    source_type=SkillSourceType.LOCAL,
                    source_ref=item.source_ref,
                    candidates=candidates,
                    metadata={
                        "skill_id": manifest.skill_id,
                        "need_interpreter": need.interpreter,
                        "normalized_query": need.normalized_query,
                    },
                )
            )
            return SkillAcquisitionResult(
                status=SkillAcquisitionStatus.LOCAL_HIT,
                skill_id=manifest.skill_id,
                manifest=manifest,
                installed_path=manifest.skill_dir or "",
                source_type=SkillSourceType.LOCAL,
                source_ref=item.source_ref,
                explanation=explanation,
            )

        explanation.append(
            self._step(
                SkillAcquisitionStage.LOCAL_MISS,
                "No runnable local first-level skill matched the natural-language need.",
                source_type=SkillSourceType.LOCAL,
                candidates=search_result.items,
                metadata={
                    "need_interpreter": need.interpreter,
                    "normalized_query": need.normalized_query,
                    "search_terms": need.search_terms,
                },
            )
        )
        return None

    async def _search_local(
        self, request: SkillAcquisitionRequest, need: SkillAcquisitionNeed
    ) -> SearchResultSchema:
        collected: dict[str, SearchResultItem] = {}
        for term in need.search_terms or [request.query]:
            result = await self.local_source.search(term, limit=request.limit)
            for item in result.items:
                collected[item.source_ref] = item

        for manifest in self.library.list_manifests():
            capabilities = manifest.capabilities
            haystack = " ".join(
                [
                    manifest.skill_id,
                    manifest.name,
                    manifest.description,
                    manifest.platform,
                    manifest.category,
                    " ".join(capabilities.domains if capabilities else []),
                    " ".join(capabilities.resources if capabilities else []),
                ]
            ).lower()
            if self._text_matches_need(haystack, need):
                enriched = SearchResultItem(
                    source_type=SkillSourceType.LOCAL,
                    source_ref=manifest.skill_id,
                    name=manifest.name,
                    description=manifest.description,
                    state=SkillSourceState.RUNNABLE,
                    metadata={
                        "category": manifest.category,
                        "platform": manifest.platform,
                        "capability_domains": capabilities.domains if capabilities else [],
                        "capability_resources": capabilities.resources if capabilities else [],
                        "capability_intents": capabilities.intents if capabilities else [],
                    },
                )
                collected[manifest.skill_id] = enriched

        return SearchResultSchema(
            query=need.normalized_query,
            items=list(collected.values())[: request.limit],
            meta={"search_terms": need.search_terms},
        )

    async def _try_remote(
        self,
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
        explanation: list[SkillAcquisitionExplanationStep],
    ) -> SkillAcquisitionResult | None:
        any_remote_candidate = False
        for source_type in request.remote_sources:
            if source_type == SkillSourceType.LOCAL:
                continue
            if source_type == SkillSourceType.GITHUB and not request.remote_source_ref:
                explanation.append(
                    self._step(
                        SkillAcquisitionStage.REMOTE_MISS,
                        "GitHub remote source was skipped because no explicit source reference was provided.",
                        source_type=source_type,
                    )
                )
                continue

            try:
                source = self.source_manager.get_source(source_type)
            except Exception as exc:
                explanation.append(
                    self._step(
                        SkillAcquisitionStage.FAILURE,
                        "Remote source is unavailable.",
                        source_type=source_type,
                        blocked_reason=self._safe_error(exc),
                    )
                )
                continue

            try:
                search_result = await self._search_remote_source(source, source_type, request, need)
            except Exception as exc:
                explanation.append(
                    self._step(
                        SkillAcquisitionStage.FAILURE,
                        "Remote source search failed.",
                        source_type=source_type,
                        blocked_reason=self._safe_error(exc),
                    )
                )
                continue

            candidates = self._matching_items(search_result.items, request, need, runnable=False)
            if not candidates:
                explanation.append(
                    self._step(
                        SkillAcquisitionStage.REMOTE_MISS,
                        "Remote source returned no installable first-level skill match.",
                        source_type=source_type,
                        candidates=search_result.items,
                    )
                )
                continue

            any_remote_candidate = True
            item = candidates[0]
            pending = self._pending_candidate(item, request, need)
            explanation.append(
                self._step(
                    SkillAcquisitionStage.REMOTE_HIT,
                    "Found installable remote first-level skill candidate.",
                    source_type=source_type,
                    source_ref=item.source_ref,
                    candidates=candidates,
                )
            )
            explanation.append(
                self._step(
                    SkillAcquisitionStage.REMOTE_CONFIRMATION_REQUIRED,
                    "Remote candidate requires user confirmation before download or install.",
                    source_type=source_type,
                    source_ref=item.source_ref,
                    candidates=[item],
                    metadata={
                        "install_reason": pending.install_reason,
                        "risk_summary": pending.risk_summary,
                        "boundary": pending.boundary,
                    },
                )
            )
            return SkillAcquisitionResult(
                status=SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED,
                source_type=source_type,
                source_ref=item.source_ref,
                pending_remote_candidate=pending,
                explanation=explanation,
            )

        if not any_remote_candidate and not any(
            step.stage == SkillAcquisitionStage.REMOTE_MISS for step in explanation
        ):
            explanation.append(
                self._step(
                    SkillAcquisitionStage.REMOTE_MISS,
                    "No remote source produced an installable first-level skill match.",
                )
            )
        return None

    async def _handle_remote_confirmation(
        self,
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
        explanation: list[SkillAcquisitionExplanationStep],
    ) -> SkillAcquisitionResult | None:
        if not request.allow_remote_search:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.REMOTE_DISABLED,
                    "Remote install confirmation cannot proceed because remote search/install is disabled.",
                    source_type=request.confirmed_source_type,
                    source_ref=request.confirmed_source_ref,
                )
            )
            return None

        if request.remote_confirmation == SkillAcquisitionRemoteConfirmation.REJECT:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.REMOTE_INSTALL_REJECTED,
                    "User rejected remote candidate installation.",
                    source_type=request.confirmed_source_type,
                    source_ref=request.confirmed_source_ref,
                    metadata={"confirmation": "reject"},
                )
            )
            return self._failed(
                explanation,
                "Remote install was rejected by the user.",
                error_code="remote_install_rejected",
                recoverable=True,
            )

        try:
            source = self.source_manager.get_source(request.confirmed_source_type)
        except Exception as exc:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Confirmed remote source is unavailable.",
                    source_type=request.confirmed_source_type,
                    source_ref=request.confirmed_source_ref,
                    blocked_reason=self._safe_error(exc),
                )
            )
            return None

        source_ref = request.confirmed_source_ref
        try:
            inspect_result = await source.inspect(source_ref)
            item = self._item_from_inspect(inspect_result)
        except Exception:
            item = None
        candidate_evidence = self._candidate_evidence(item, source_ref)

        platform = request.platform or need.platform or (
            item.metadata.get("platform") if item else None
        )
        category = request.category or need.category or (
            item.metadata.get("category") if item else None
        )
        try:
            install_result = await source.install(
                source_ref,
                platform=platform or "generic",
                category=category or "tools",
                target_library=self.library,
                candidate_name=item.name if item else "",
                candidate_description=item.description if item else "",
                need_terms=self._need_terms(need),
            )
        except Exception as exc:
            blocked_reason = self._safe_error(exc)
            error_code = "skills_add_failed" if self._looks_like_skills_add_failure(blocked_reason) else "remote_install_failed"
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Remote installation raised a bounded failure.",
                    source_type=request.confirmed_source_type,
                    source_ref=source_ref,
                    blocked_reason=blocked_reason,
                    metadata={"error_code": error_code, "candidate": candidate_evidence},
                )
            )
            return self._failed(
                explanation,
                "Remote installation raised a bounded failure.",
                error_code=error_code,
                remote_install_evidence=candidate_evidence,
            )
        if install_result.state != SkillSourceState.RUNNABLE or not install_result.skill_id:
            blocked_reason = install_result.error or "remote install blocked"
            error_code = "remote_install_failed"
            if self._looks_like_skills_add_failure(blocked_reason):
                error_code = "skills_add_failed"
                blocked_reason = "skills_add_failed"
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Remote installation did not produce a runnable local skill.",
                    source_type=request.confirmed_source_type,
                    source_ref=source_ref,
                    blocked_reason=blocked_reason,
                    metadata={
                        "error_code": error_code,
                        "candidate": candidate_evidence,
                    },
                )
            )
            return self._failed(
                explanation,
                "Remote installation did not produce a runnable local skill.",
                error_code=error_code,
                recoverable=True,
                remote_install_evidence=candidate_evidence,
            )

        eligibility = await self.local_source.check_eligibility(install_result.skill_id)
        if not eligibility.is_runnable:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Installed remote skill failed local runnable validation.",
                    source_type=request.confirmed_source_type,
                    source_ref=source_ref,
                    blocked_reason="; ".join(eligibility.errors) or "local eligibility failed",
                    metadata={
                        "error_code": "remote_install_failed",
                        "candidate": candidate_evidence,
                        "installed_skill_id": install_result.skill_id,
                    },
                )
            )
            return self._failed(
                explanation,
                "Installed remote skill failed local runnable validation.",
                error_code="remote_install_failed",
                recoverable=True,
                remote_install_evidence={
                    **candidate_evidence,
                    "installed_skill_id": install_result.skill_id,
                },
            )

        manifest = self.library.get_manifest(install_result.skill_id)
        usability_result = await self._verify_remote_install_usability(
            request=request,
            need=need,
            manifest=manifest,
            explanation=explanation,
            dependency_install_confirmed=False,
            candidate_evidence=candidate_evidence,
        )
        if usability_result is not None:
            return usability_result

        # Verification failed and no pending dependency confirmation was returned.
        return None

    async def _handle_dependency_confirmation(
        self,
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
        explanation: list[SkillAcquisitionExplanationStep],
    ) -> SkillAcquisitionResult | None:
        source_type = None
        source_ref = ""
        try:
            manifest = self.library.get_manifest(request.confirmed_skill_id)
            try:
                source_type = SkillSourceType(manifest.source_type)
            except Exception:
                source_type = None
            source_ref = manifest.source_ref
        except Exception as exc:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Confirmed dependency skill is unavailable.",
                    blocked_reason=self._safe_error(exc),
                )
            )
            return None

        if request.dependency_confirmation == SkillAcquisitionDependencyConfirmation.REJECT:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.DEPENDENCY_INSTALL_REJECTED,
                    "User rejected dependency installation.",
                    source_type=source_type,
                    source_ref=source_ref,
                    metadata={
                        "skill_id": manifest.skill_id,
                        "dependency_plan_id": request.confirmed_dependency_plan_id,
                    },
                )
            )
            evidence = self._manifest_identity_seed(manifest)
            return self._failed(
                explanation,
                "Dependency installation was rejected by the user.",
                error_code="dependency_install_rejected",
                recoverable=True,
                remote_install_evidence=evidence,
            )

        if not request.allow_dependency_install:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Dependency installation is disabled by request.",
                    source_type=source_type,
                    source_ref=source_ref,
                    blocked_reason="allow_dependency_install=false",
                    metadata={"error_code": "dependency_install_failed"},
                )
            )
            return self._failed(
                explanation,
                "Dependency installation is disabled by request.",
                error_code="dependency_install_failed",
                recoverable=True,
                remote_install_evidence=self._manifest_identity_seed(manifest),
            )

        explanation.append(
            self._step(
                SkillAcquisitionStage.DEPENDENCY_INSTALL,
                "Installing allowlisted dependencies after user confirmation.",
                source_type=source_type,
                source_ref=source_ref,
                metadata={
                    "skill_id": manifest.skill_id,
                    "dependency_plan_id": request.confirmed_dependency_plan_id,
                },
            )
        )
        return await self._verify_remote_install_usability(
            request=request,
            need=need,
            manifest=manifest,
            explanation=explanation,
            dependency_install_confirmed=True,
            candidate_evidence=self._manifest_identity_seed(manifest),
        )

    async def _verify_remote_install_usability(
        self,
        *,
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
        manifest: Any,
        explanation: list[SkillAcquisitionExplanationStep],
        dependency_install_confirmed: bool,
        candidate_evidence: dict[str, Any] | None = None,
    ) -> SkillAcquisitionResult | None:
        bundle = self.library.load_bundle(manifest.skill_id)
        verification_inputs = await self._verification_inputs_from_acquisition(request, need)
        candidate_evidence = candidate_evidence or self._manifest_identity_seed(manifest)
        gate = await self.usability_verifier.verify(
            bundle=bundle,
            need=need,
            verification_inputs=verification_inputs,
            allow_dependency_install=request.allow_dependency_install,
            dependency_install_confirmed=dependency_install_confirmed,
            candidate_evidence=candidate_evidence,
        )
        gate.verification.provider = self._provider_name_for_manifest(manifest)
        gate.verification.source_type = str(manifest.source_type or "")
        gate.verification.is_mock_or_demo = self._is_mock_or_demo_manifest(manifest)
        gate.verification.semantic_verification_status = (
            "completed" if gate.verification.execution_verified else "failed"
        )
        remote_install_evidence = {
            **candidate_evidence,
            **(gate.verification.identity_evidence or {}),
            "identity_match": gate.verification.identity_match,
            "mismatch_reason": gate.verification.blocked_reason
            if gate.verification.error_code == "installed_skill_mismatch"
            else "",
        }
        source_type = None
        try:
            source_type = SkillSourceType(manifest.source_type)
        except Exception:
            pass

        if gate.pending_dependency_plan is not None:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.DEPENDENCY_CONFIRMATION_REQUIRED,
                    "Installed remote skill requires user confirmation before dependency installation.",
                    source_type=source_type,
                    source_ref=manifest.source_ref,
                    blocked_reason=", ".join(gate.pending_dependency_plan.dependencies),
                    metadata={
                        "skill_id": manifest.skill_id,
                        "dependency_plan_id": gate.pending_dependency_plan.plan_id,
                        "error_code": "dependency_confirmation_required",
                        "remote_install_evidence": remote_install_evidence,
                    },
                )
            )
            return SkillAcquisitionResult(
                status=SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED,
                skill_id=manifest.skill_id,
                manifest=manifest,
                installed_path=manifest.skill_dir or "",
                source_type=source_type,
                source_ref=manifest.source_ref,
                pending_dependency_plan=gate.pending_dependency_plan,
                usability_verification=gate.verification,
                remote_install_evidence=remote_install_evidence,
                error_code="dependency_confirmation_required",
                explanation=explanation,
            )

        if not gate.verification.execution_verified:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.EXECUTION_VERIFICATION_FAILED,
                    "Installed remote skill failed dependency or execution usability verification.",
                    source_type=source_type,
                    source_ref=manifest.source_ref,
                    blocked_reason=gate.verification.blocked_reason
                    or gate.verification.summary
                    or "remote usability verification failed",
                    metadata={
                        "skill_id": manifest.skill_id,
                        "missing_dependencies": gate.verification.missing_dependencies,
                        "execution_status": gate.verification.execution_status,
                        "error_code": gate.verification.error_code
                        or "execution_verification_failed",
                        "output_summary": gate.verification.output_summary,
                        "remote_install_evidence": remote_install_evidence,
                    },
                )
            )
            return self._failed(
                explanation,
                "Installed remote skill failed dependency or execution usability verification.",
                error_code=gate.verification.error_code
                or "execution_verification_failed",
                recoverable=True,
                remote_install_evidence=remote_install_evidence,
                usability_verification=gate.verification,
                skill_id=manifest.skill_id,
                manifest=manifest,
                installed_path=manifest.skill_dir or "",
                source_type=source_type,
                source_ref=manifest.source_ref,
            )

        explanation.append(
            self._step(
                SkillAcquisitionStage.EXECUTION_VERIFICATION,
                "Installed remote skill passed dependency readiness and minimum execution verification.",
                source_type=source_type,
                source_ref=manifest.source_ref,
                metadata={
                    "skill_id": manifest.skill_id,
                    "execution_status": gate.verification.execution_status,
                    "report_path": gate.verification.report_path,
                    "execution_verified": True,
                },
            )
        )
        explanation.append(
            self._step(
                SkillAcquisitionStage.REMOTE_INSTALL,
                "Installed confirmed remote first-level skill and verified direct usability.",
                source_type=source_type,
                source_ref=manifest.source_ref,
                metadata={
                    "skill_id": manifest.skill_id,
                    "confirmation": "confirm",
                    "execution_verified": True,
                    "remote_install_evidence": remote_install_evidence,
                },
            )
        )
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.REMOTE_INSTALL,
            skill_id=manifest.skill_id,
            manifest=manifest,
            installed_path=manifest.skill_dir or "",
            source_type=source_type,
            source_ref=manifest.source_ref,
            usability_verification=gate.verification,
            remote_install_evidence=remote_install_evidence,
            explanation=explanation,
        )

    async def _try_create_fallback(
        self,
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
        explanation: list[SkillAcquisitionExplanationStep],
    ) -> SkillAcquisitionResult | None:
        creation_request = self._creation_request_from_acquisition(request, need)
        if creation_request is None:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Creation fallback could not start.",
                    blocked_reason="platform and category are required when creation_request cannot be derived",
                )
            )
            return None

        creation = await self.creation_service.create_skill(creation_request)
        if isinstance(creation, SkillCreationFailure):
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Creation fallback failed.",
                    blocked_reason=creation.message,
                    metadata={
                        "stage": creation.stage.value,
                        "error_code": creation.error_code,
                        "recoverable": creation.recoverable,
                    },
                )
            )
            return None

        explanation.append(
            self._step(
                SkillAcquisitionStage.LOCAL_CREATE_FALLBACK,
                "Created controlled local first-level skill after enabled acquisition paths missed or were declined.",
                source_type=SkillSourceType.LOCAL_FACTORY,
                source_ref=creation.manifest.skill_id,
                metadata={
                    "skill_id": creation.manifest.skill_id,
                    "execution_verified": creation.execution_verification.verified,
                },
            )
        )
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK,
            skill_id=creation.manifest.skill_id,
            manifest=creation.manifest,
            installed_path=creation.skill_path,
            source_type=SkillSourceType.LOCAL_FACTORY,
            source_ref=creation.manifest.skill_id,
            explanation=explanation,
        )

    async def _search_remote_source(
        self,
        source: Any,
        source_type: SkillSourceType,
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
    ) -> SearchResultSchema:
        if request.remote_source_ref:
            inspected = await source.inspect(request.remote_source_ref)
            item = self._item_from_inspect(inspected)
            items = [item] if item is not None else []
            return SearchResultSchema(
                query=request.remote_source_ref,
                items=items,
                meta={"explicit_source_ref": True},
            )

        collected: dict[str, SearchResultItem] = {}
        for term in need.search_terms or [request.query]:
            result = await source.search(term, limit=request.limit)
            for item in result.items:
                collected[item.source_ref] = item
            if collected:
                break
        return SearchResultSchema(
            query=need.normalized_query,
            items=list(collected.values())[: request.limit],
            meta={"source_type": source_type.value, "search_terms": need.search_terms},
        )

    @staticmethod
    def _item_from_inspect(inspected: InspectResultSchema) -> SearchResultItem | None:
        if inspected.state != SkillSourceState.INSTALLABLE:
            return None
        return SearchResultItem(
            source_type=inspected.source_type,
            source_ref=inspected.source_ref,
            name=inspected.name,
            description=inspected.description,
            github_url=inspected.github_url,
            skill_url=inspected.skill_url,
            state=inspected.state,
            metadata=inspected.metadata,
        )

    def _matching_items(
        self,
        items: Iterable[SearchResultItem],
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
        *,
        runnable: bool,
    ) -> list[SearchResultItem]:
        expected_state = SkillSourceState.RUNNABLE if runnable else SkillSourceState.INSTALLABLE
        matches = []
        platform = request.platform or need.platform
        category = request.category or need.category
        for item in items:
            if item.state != expected_state:
                continue
            item_platform = item.metadata.get("platform")
            item_category = item.metadata.get("category")
            domains, resources, intents = self._item_capability_sets(item)
            platform_matches_capability = bool(platform and platform.lower() in domains)
            category_matches_capability = bool(
                category
                and (
                    category.lower() in resources
                    or category.lower() in intents
                    or self._compatible_resource(category.lower(), resources)
                )
            )
            if platform and item_platform and item_platform != platform and not platform_matches_capability:
                continue
            if category and item_category and item_category != category and not category_matches_capability:
                continue
            if (platform or category) and not item_platform and not item_category:
                haystack = " ".join(
                    [
                        item.name,
                        item.description,
                        item.source_ref,
                        str(item.metadata.get("name", "")),
                        str(item.metadata.get("description", "")),
                    ]
                ).lower()
                if not self._text_matches_need(haystack, need):
                    continue
            matches.append(item)
        return sorted(
            matches,
            key=lambda item: self._match_rank(item, request, need),
            reverse=True,
        )[: request.limit]

    def _creation_request_from_acquisition(
        self, request: SkillAcquisitionRequest, need: SkillAcquisitionNeed
    ) -> SkillCreationRequest | None:
        if request.creation_request is not None:
            return request.creation_request
        platform = request.platform or need.platform
        category = request.category or need.category
        if not platform or not category:
            return None
        adapter_name = "mock" if request.allow_mock_fallback else self._default_adapter_name(platform, category)
        return SkillCreationRequest(
            platform=platform,
            category=category,
            name=f"Controlled {platform} {category} Skill",
            description=f"Controlled first-level skill for: {request.query}",
            adapter_name=adapter_name,
            verification_inputs={"query": request.query, **need.constraints},
        )

    @staticmethod
    def _default_adapter_name(platform: str, category: str) -> str:
        if platform == "weather" and category == "forecast":
            return "open_meteo"
        return "mock"

    async def _verification_inputs_from_acquisition(
        self,
        request: SkillAcquisitionRequest, need: SkillAcquisitionNeed
    ) -> dict[str, Any]:
        fallback = (
            dict(request.verification_inputs)
            if request.verification_inputs
            else {"query": request.query, **need.constraints}
        )
        decision = await policy_service.normalize_arguments(
            PolicyContext(
                policy_task=PolicyTask.SKILL_INPUTS,
                user_text=request.query,
                known_inputs=fallback,
                required_inputs=["query"],
                skill_context={
                    "platform": request.platform or need.platform,
                    "category": request.category or need.category,
                    "need": need.model_dump(mode="json"),
                },
                tool_context={
                    "tool_name": "skill_acquisition_verification",
                    "allowed_fields": list(
                        dict.fromkeys(
                            [
                                "query",
                                "city",
                                "location",
                                "destination",
                                "to_city",
                                "from_city",
                                "date_range",
                                "travelers",
                                *fallback.keys(),
                                *need.constraints.keys(),
                            ]
                        )
                    ),
                },
                risk_level=PolicyRisk.MEDIUM,
            ),
            fallback_inputs=fallback,
        )
        normalized = dict(fallback)
        normalized.update(
            {
                key: value
                for key, value in decision.normalized_inputs.items()
                if value not in (None, "")
            }
        )
        return normalized

    def _pending_candidate(
        self,
        item: SearchResultItem,
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
    ) -> PendingRemoteCandidate:
        platform = request.platform or need.platform or item.metadata.get("platform")
        category = request.category or need.category or item.metadata.get("category")
        return PendingRemoteCandidate(
            source_type=item.source_type,
            source_ref=item.source_ref,
            name=item.name,
            description=item.description[:240],
            platform=platform,
            category=category,
            install_reason=(
                f"Remote candidate matches first-level need '{need.normalized_query}'"
            ),
            risk_summary=(
                "Remote install may download external skill content and must be confirmed by the user."
            ),
            boundary=(
                "P2-2 installs a single first-level skill only; it does not assemble or execute second-level skills."
            ),
        )

    @staticmethod
    def _text_matches_need(haystack: str, need: SkillAcquisitionNeed) -> bool:
        required = [value for value in [need.platform, need.category] if value]
        if required and all(value.lower() in haystack for value in required):
            return True
        for term in need.search_terms:
            lowered = term.lower()
            if lowered and lowered in haystack:
                return True
        return False

    @staticmethod
    def _compatible_resource(category: str, resources: set[str]) -> bool:
        aliases = {
            "content": {"route", "itinerary", "recommend", "attraction", "travel"},
            "route": {"content", "travel", "attraction"},
            "itinerary": {"content", "travel", "attraction"},
            "food": {"restaurant", "dining", "local_life"},
            "hotel": {"lodging", "travel"},
            "attraction": {"ticket", "tickets", "poi", "travel"},
            "ticket": {"attraction", "product", "travel"},
        }
        return bool(resources.intersection(aliases.get(category, set())))

    @classmethod
    def _match_rank(
        cls,
        item: SearchResultItem,
        request: SkillAcquisitionRequest,
        need: SkillAcquisitionNeed,
    ) -> float:
        score = 0.0
        domains, resources, intents = cls._item_capability_sets(item)
        platform = (request.platform or need.platform or "").lower()
        category = (request.category or need.category or "").lower()
        if platform and (platform == str(item.metadata.get("platform", "")).lower() or platform in domains):
            score += 3
        if category and (
            category == str(item.metadata.get("category", "")).lower()
            or category in resources
            or category in intents
            or cls._compatible_resource(category, resources)
        ):
            score += 3
        for term in need.search_terms:
            lowered = str(term).lower()
            if lowered in domains or lowered in resources or lowered in intents:
                score += 1
        if item.state == SkillSourceState.RUNNABLE:
            score += 1
        return score

    @staticmethod
    def _item_capability_sets(
        item: SearchResultItem,
    ) -> tuple[set[str], set[str], set[str]]:
        capabilities = item.metadata.get("capabilities") or {}
        if not isinstance(capabilities, dict):
            capabilities = {}
        domains = {
            str(value).lower()
            for value in [
                *(item.metadata.get("capability_domains") or []),
                *(capabilities.get("domains") or []),
            ]
        }
        resources = {
            str(value).lower()
            for value in [
                *(item.metadata.get("capability_resources") or []),
                *(capabilities.get("resources") or []),
            ]
        }
        intents = {
            str(value).lower()
            for value in [
                *(item.metadata.get("capability_intents") or []),
                *(capabilities.get("intents") or []),
            ]
        }
        return domains, resources, intents

    @staticmethod
    def _need_terms(need: SkillAcquisitionNeed) -> list[str]:
        terms = [
            need.normalized_query,
            need.platform or "",
            need.category or "",
            *need.search_terms,
        ]
        unique: list[str] = []
        for term in terms:
            text = str(term or "").strip()
            if text and text not in unique:
                unique.append(text)
        return unique

    @staticmethod
    def _candidate_evidence(
        item: SearchResultItem | None, source_ref: str
    ) -> dict[str, Any]:
        metadata = item.metadata if item is not None and isinstance(item.metadata, dict) else {}
        metadata_summary = {
            key: metadata.get(key)
            for key in (
                "name",
                "description",
                "package",
                "githubUrl",
                "github_url",
                "sourceRef",
                "source_ref",
                "platform",
                "category",
                "capabilities",
            )
            if metadata.get(key) not in (None, "")
        }
        return {
            "source_type": item.source_type.value if item else "",
            "source_ref": item.source_ref if item else source_ref,
            "name": item.name if item else "",
            "description": item.description if item else "",
            "metadata_summary": json.dumps(metadata_summary, ensure_ascii=False)[:480],
        }

    @staticmethod
    def _manifest_identity_seed(manifest: Any) -> dict[str, Any]:
        return {
            "source_type": str(getattr(manifest, "source_type", "") or ""),
            "source_ref": str(getattr(manifest, "source_ref", "") or ""),
            "name": str(getattr(manifest, "name", "") or ""),
            "description": str(getattr(manifest, "description", "") or ""),
            "installed_skill_id": str(getattr(manifest, "skill_id", "") or ""),
            "installed_path": str(getattr(manifest, "skill_dir", "") or ""),
        }

    @staticmethod
    def _looks_like_skills_add_failure(text: str) -> bool:
        lowered = (text or "").lower()
        return "skills add" in lowered and (
            "rc=1" in lowered or "exit code 1" in lowered or "failed" in lowered
        )

    def _step(
        self,
        stage: SkillAcquisitionStage,
        reason: str,
        *,
        source_type: SkillSourceType | None = None,
        source_ref: str = "",
        candidates: Iterable[SearchResultItem] | None = None,
        blocked_reason: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> SkillAcquisitionExplanationStep:
        candidate_summary = self._candidate_summary(candidates or [])
        return SkillAcquisitionExplanationStep(
            stage=stage,
            reason=reason,
            source_type=source_type,
            source_ref=source_ref,
            candidate_count=len(candidate_summary),
            candidates=candidate_summary,
            blocked_reason=blocked_reason[:240] if blocked_reason else "",
            metadata=metadata or {},
        )

    @staticmethod
    def _candidate_summary(items: Iterable[SearchResultItem]) -> list[dict[str, Any]]:
        summary = []
        for item in list(items)[:5]:
            summary.append(
                {
                    "source_type": item.source_type.value,
                    "source_ref": item.source_ref,
                    "name": item.name,
                    "description": item.description[:160],
                    "state": item.state.value,
                    "platform": item.metadata.get("platform"),
                    "category": item.metadata.get("category"),
                    "provider": item.metadata.get("provider")
                    or item.metadata.get("adapter_name")
                    or item.source_type.value,
                }
            )
        return summary

    @staticmethod
    def _provider_name_for_manifest(manifest: Any) -> str:
        adapter = str(getattr(manifest, "adapter_name", "") or "")
        source_type = str(getattr(manifest, "source_type", "") or "")
        if adapter and adapter != "mock":
            return adapter
        if "mock" in adapter.lower():
            return "mock"
        return source_type or "unknown"

    @staticmethod
    def _is_mock_or_demo_manifest(manifest: Any) -> bool:
        text = json.dumps(
            {
                "skill_id": getattr(manifest, "skill_id", ""),
                "name": getattr(manifest, "name", ""),
                "description": getattr(manifest, "description", ""),
                "adapter_name": getattr(manifest, "adapter_name", ""),
                "source_type": getattr(manifest, "source_type", ""),
            },
            ensure_ascii=False,
        ).lower()
        return "mock" in text or "demo" in text or "示例" in text

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return str(exc).splitlines()[0][:240]

    @staticmethod
    def _failed(
        explanation: list[SkillAcquisitionExplanationStep],
        failure: str,
        *,
        error_code: str = "",
        recoverable: bool = True,
        remote_install_evidence: dict[str, Any] | None = None,
        usability_verification: Any | None = None,
        skill_id: str = "",
        manifest: Any | None = None,
        installed_path: str = "",
        source_type: SkillSourceType | None = None,
        source_ref: str = "",
    ) -> SkillAcquisitionResult:
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.FAILED,
            skill_id=skill_id,
            manifest=manifest,
            installed_path=installed_path,
            source_type=source_type,
            source_ref=source_ref,
            usability_verification=usability_verification,
            remote_install_evidence=remote_install_evidence or {},
            error_code=error_code,
            recoverable=recoverable,
            explanation=explanation,
            failure=failure,
        )


skill_acquisition_service = SkillAcquisitionService()
