from __future__ import annotations

from typing import Any, Iterable

from pydantic import ValidationError

from modules.data_ingest.skill_registry.creation_service import (
    SkillCreationService,
    skill_creation_service,
)
from modules.data_ingest.skill_registry.registry import LocalSkillLibrary, skill_library
from modules.data_ingest.skill_registry.sources.local import LocalSkillSource
from modules.data_ingest.skill_registry.sources.manager import (
    SkillSourceManager,
    skill_source_manager,
)
from shared.schemas.skill_acquisition import (
    SkillAcquisitionExplanationStep,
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


class SkillAcquisitionService:
    def __init__(
        self,
        *,
        library: LocalSkillLibrary | None = None,
        local_source: LocalSkillSource | None = None,
        source_manager: SkillSourceManager | None = None,
        creation_service: SkillCreationService | None = None,
    ) -> None:
        self.library = library or skill_library
        self.local_source = local_source or LocalSkillSource(self.library)
        self.source_manager = source_manager or skill_source_manager
        self.creation_service = creation_service or skill_creation_service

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

        local_result = await self._try_local(payload, explanation)
        if local_result is not None:
            return local_result

        remote_result = await self._try_remote(payload, explanation)
        if remote_result is not None:
            return remote_result

        if payload.allow_create_fallback:
            create_result = await self._try_create_fallback(payload, explanation)
            if create_result is not None:
                return create_result

        if not any(step.stage == SkillAcquisitionStage.FAILURE for step in explanation):
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "No first-level skill could be acquired.",
                    blocked_reason="local and remote sources did not provide a runnable skill",
                )
            )
        return self._failed(explanation, "No first-level skill could be acquired.")

    async def _try_local(
        self,
        request: SkillAcquisitionRequest,
        explanation: list[SkillAcquisitionExplanationStep],
    ) -> SkillAcquisitionResult | None:
        try:
            search_result = await self.local_source.search(request.query, limit=request.limit)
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

        candidates = self._matching_items(search_result.items, request, runnable=True)
        if candidates:
            item = candidates[0]
            manifest = self.library.get_manifest(item.source_ref)
            explanation.append(
                self._step(
                    SkillAcquisitionStage.LOCAL_HIT,
                    "Found runnable local first-level skill.",
                    source_type=SkillSourceType.LOCAL,
                    source_ref=item.source_ref,
                    candidates=candidates,
                    metadata={"skill_id": manifest.skill_id},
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
                "No runnable local first-level skill matched the request.",
                source_type=SkillSourceType.LOCAL,
                candidates=search_result.items,
            )
        )
        return None

    async def _try_remote(
        self,
        request: SkillAcquisitionRequest,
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
                search_result = await self._search_remote_source(source, source_type, request)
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

            candidates = self._matching_items(search_result.items, request, runnable=False)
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
            explanation.append(
                self._step(
                    SkillAcquisitionStage.REMOTE_HIT,
                    "Found installable remote first-level skill candidate.",
                    source_type=source_type,
                    source_ref=item.source_ref,
                    candidates=candidates,
                )
            )

            install_result = await source.install(
                item.source_ref,
                platform=request.platform or item.metadata.get("platform") or "generic",
                category=request.category or item.metadata.get("category") or "tools",
            )
            if install_result.state != SkillSourceState.RUNNABLE or not install_result.skill_id:
                explanation.append(
                    self._step(
                        SkillAcquisitionStage.FAILURE,
                        "Remote installation did not produce a runnable local skill.",
                        source_type=source_type,
                        source_ref=item.source_ref,
                        blocked_reason=install_result.error or "remote install blocked",
                    )
                )
                continue

            eligibility = await self.local_source.check_eligibility(install_result.skill_id)
            if not eligibility.is_runnable:
                explanation.append(
                    self._step(
                        SkillAcquisitionStage.FAILURE,
                        "Installed remote skill failed local runnable validation.",
                        source_type=source_type,
                        source_ref=item.source_ref,
                        blocked_reason="; ".join(eligibility.errors) or "local eligibility failed",
                    )
                )
                continue

            manifest = self.library.get_manifest(install_result.skill_id)
            explanation.append(
                self._step(
                    SkillAcquisitionStage.REMOTE_INSTALL,
                    "Installed remote first-level skill and verified local runnable state.",
                    source_type=source_type,
                    source_ref=item.source_ref,
                    metadata={"skill_id": manifest.skill_id},
                )
            )
            return SkillAcquisitionResult(
                status=SkillAcquisitionStatus.REMOTE_INSTALL,
                skill_id=manifest.skill_id,
                manifest=manifest,
                installed_path=install_result.installed_path,
                source_type=source_type,
                source_ref=item.source_ref,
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

    async def _try_create_fallback(
        self,
        request: SkillAcquisitionRequest,
        explanation: list[SkillAcquisitionExplanationStep],
    ) -> SkillAcquisitionResult | None:
        creation_request = self._creation_request_from_acquisition(request)
        if creation_request is None:
            explanation.append(
                self._step(
                    SkillAcquisitionStage.FAILURE,
                    "Creation fallback could not start.",
                    blocked_reason="platform and category are required when creation_request is not provided",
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
                "Created controlled local first-level skill after local and remote acquisition missed.",
                source_type=SkillSourceType.LOCAL_FACTORY,
                source_ref=creation.manifest.skill_id,
                metadata={"skill_id": creation.manifest.skill_id},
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
        return await source.search(request.query, limit=request.limit)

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
        *,
        runnable: bool,
    ) -> list[SearchResultItem]:
        expected_state = SkillSourceState.RUNNABLE if runnable else SkillSourceState.INSTALLABLE
        matches = []
        for item in items:
            if item.state != expected_state:
                continue
            platform = item.metadata.get("platform")
            category = item.metadata.get("category")
            if request.platform and platform and platform != request.platform:
                continue
            if request.category and category and category != request.category:
                continue
            matches.append(item)
        return matches[: request.limit]

    def _creation_request_from_acquisition(
        self, request: SkillAcquisitionRequest
    ) -> SkillCreationRequest | None:
        if request.creation_request is not None:
            return request.creation_request
        if not request.platform or not request.category:
            return None
        return SkillCreationRequest(
            platform=request.platform,
            category=request.category,
            name=f"Controlled {request.platform} {request.category} Skill",
            description=f"Controlled first-level skill for: {request.query}",
            adapter_name="mock",
            verification_inputs={"query": request.query},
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
            blocked_reason=blocked_reason,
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
                }
            )
        return summary

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return str(exc).splitlines()[0][:240]

    @staticmethod
    def _failed(
        explanation: list[SkillAcquisitionExplanationStep],
        failure: str,
    ) -> SkillAcquisitionResult:
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.FAILED,
            explanation=explanation,
            failure=failure,
        )


skill_acquisition_service = SkillAcquisitionService()
