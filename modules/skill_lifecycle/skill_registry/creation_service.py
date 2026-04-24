from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from modules.data_ingest.core.models import Category, Platform
from modules.skill_lifecycle.skill_registry.factory import SkillFactory
from modules.skill_lifecycle.skill_registry.registry import LocalSkillLibrary, skill_library
from modules.skill_lifecycle.skill_registry.sources.local import LocalSkillSource
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
from shared.schemas.data_result import DataResult
from shared.schemas.skill_creation import (
    SkillCreationFailure,
    SkillCreationMode,
    SkillCreationRequest,
    SkillCreationResult,
    SkillCreationStage,
    SkillExecutionVerificationSummary,
    SkillRegistrationSummary,
)
from shared.schemas.skill_manifest import SkillCapabilityManifest
from shared.utils.exceptions import ToolError


class SkillCreationService:
    def __init__(
        self,
        *,
        library: LocalSkillLibrary | None = None,
        factory: SkillFactory | None = None,
        local_source: LocalSkillSource | None = None,
        skill_engine: SkillEngineExecuteTool | None = None,
        allowed_roots: list[Path] | None = None,
    ) -> None:
        self.library = library or skill_library
        self.factory = factory or SkillFactory(self.library)
        self.local_source = local_source or LocalSkillSource(self.library)
        self.skill_engine = skill_engine or self._build_skill_engine()
        self.allowed_roots = [root.resolve() for root in (allowed_roots or [self.library.root])]

    async def create_skill(
        self, request: SkillCreationRequest | dict[str, Any]
    ) -> SkillCreationResult | SkillCreationFailure:
        try:
            payload = (
                request
                if isinstance(request, SkillCreationRequest)
                else SkillCreationRequest(**request)
            )
            target_root = self._resolve_target_root(payload.target_root)
            self._validate_request(payload)
        except (ValidationError, ValueError, ToolError) as exc:
            return self._failure(
                stage=SkillCreationStage.CONTRACT_VALIDATION_FAILED,
                error_code="INVALID_CREATION_REQUEST",
                message="Skill creation request is invalid.",
                details={"reason": str(exc)},
                recoverable=True,
            )

        capabilities = payload.capabilities or self._default_capabilities(payload)

        try:
            bundle = self.factory.build_skill_bundle(
                platform=payload.platform,
                category=payload.category,
                description=payload.description,
                adapter_spec={"adapter_name": payload.adapter_name},
                name=payload.name,
                capabilities=capabilities,
                target_root=target_root,
                source_type="local_factory",
                source_ref="controlled_template",
                installed_by="skill_creation_framework",
            )
        except Exception as exc:
            return self._failure(
                stage=SkillCreationStage.TEMPLATE_GENERATION_FAILED,
                error_code="TEMPLATE_GENERATION_FAILED",
                message="Failed to generate controlled skill bundle.",
                details={"reason": str(exc)},
                recoverable=True,
            )

        try:
            manifest = self.library.register_bundle(
                bundle,
                source_type="local_factory",
                source_ref="controlled_template",
                installed_by="skill_creation_framework",
                allow_overwrite=False,
            )
        except Exception as exc:
            return self._failure(
                stage=SkillCreationStage.REGISTRATION_FAILED,
                error_code="REGISTRATION_FAILED",
                message="Failed to register created skill bundle.",
                details={
                    "reason": str(exc),
                    "skill_id": bundle.manifest.skill_id,
                    "target_path": str(bundle.skill_path or ""),
                },
                recoverable=False,
            )

        eligibility = await self.local_source.check_eligibility(manifest.skill_id)
        if not eligibility.is_runnable:
            return self._failure(
                stage=SkillCreationStage.ELIGIBILITY_FAILED,
                error_code="ELIGIBILITY_FAILED",
                message="Created skill did not pass local runnable validation.",
                details={
                    "skill_id": manifest.skill_id,
                    "errors": eligibility.errors,
                    "missing_dependencies": eligibility.missing_dependencies,
                },
                recoverable=True,
            )

        verification = await self._verify_execution(
            skill_id=manifest.skill_id,
            verification_inputs=payload.verification_inputs,
        )
        if not verification.verified:
            return self._failure(
                stage=SkillCreationStage.EXECUTION_VERIFICATION_FAILED,
                error_code="EXECUTION_VERIFICATION_FAILED",
                message="Created skill failed minimal execution verification.",
                details={
                    "skill_id": manifest.skill_id,
                    "summary": verification.summary,
                    "status": verification.status,
                    "report_path": verification.report_path,
                },
                recoverable=True,
            )

        created_files = [
            str(Path(manifest.skill_dir or "") / filename)
            for filename in ("SKILL.md", "skill.json", "manifest.json", "adapter_config.json")
        ]
        return SkillCreationResult(
            manifest=manifest,
            skill_path=manifest.skill_dir or "",
            registration=SkillRegistrationSummary(
                source_type=manifest.source_type,
                source_ref=manifest.source_ref,
                installed_by=manifest.installed_by,
            ),
            eligibility_check=eligibility,
            execution_verification=verification,
            created_files=created_files,
        )

    def _validate_request(self, request: SkillCreationRequest) -> None:
        if request.creation_mode != SkillCreationMode.CONTROLLED_TEMPLATE:
            raise ValueError(f"Unsupported creation_mode={request.creation_mode}")
        if request.platform not in {item.value for item in Platform}:
            raise ValueError(f"Unsupported platform={request.platform}")
        if request.category not in {item.value for item in Category}:
            raise ValueError(f"Unsupported category={request.category}")
        executable_modes = (
            request.capabilities.executable_modes
            if request.capabilities is not None
            else ["single_skill_run"]
        )
        if "single_skill_run" not in executable_modes:
            raise ValueError("Controlled first-level skills must declare single_skill_run")
        if "query" not in request.verification_inputs:
            raise ValueError("verification_inputs.query is required")

    def _resolve_target_root(self, target_root: str | None) -> Path:
        root = Path(target_root).resolve() if target_root else self.library.root.resolve()
        if root not in self.allowed_roots:
            raise ValueError(f"Unsupported target_root={root}")
        return root

    @staticmethod
    def _default_capabilities(request: SkillCreationRequest) -> SkillCapabilityManifest:
        return SkillCapabilityManifest(
            domains=[request.platform],
            resources=[request.category],
            intents=["search"],
            executable_modes=["single_skill_run"],
        )

    async def _verify_execution(
        self,
        *,
        skill_id: str,
        verification_inputs: dict[str, Any],
    ) -> SkillExecutionVerificationSummary:
        bundle = self.library.load_bundle(skill_id)
        result = await self.skill_engine.execute(
            skill_markdown=bundle.skill_markdown,
            inputs=verification_inputs,
        )
        if not result.success:
            return SkillExecutionVerificationSummary(
                verified=False,
                status=result.status or "failed",
                summary=result.error_summary or result.error or "Skill execution failed",
            )

        try:
            payload = json.loads(str(result.output))
            steps = payload.get("steps") or []
            last_output = steps[-1]["output"] if steps else ""
            data_result = DataResult(**json.loads(last_output))
            return SkillExecutionVerificationSummary(
                verified=True,
                status=result.status or "completed",
                report_path=str(payload.get("result_path") or ""),
                summary=f"Verified DataResult output for skill '{skill_id}'.",
                run_id=str(payload.get("run_id") or ""),
                output_preview=(last_output[:200] if isinstance(last_output, str) else None),
                data_result_total=data_result.total,
            )
        except Exception as exc:
            return SkillExecutionVerificationSummary(
                verified=False,
                status="failed",
                summary=f"Execution verification output was invalid: {exc}",
            )

    @staticmethod
    def _failure(
        *,
        stage: SkillCreationStage,
        error_code: str,
        message: str,
        details: dict[str, Any],
        recoverable: bool,
    ) -> SkillCreationFailure:
        return SkillCreationFailure(
            error_code=error_code,
            message=message,
            stage=stage,
            details=details,
            recoverable=recoverable,
        )

    @staticmethod
    def _build_skill_engine() -> SkillEngineExecuteTool:
        engine = SkillEngineExecuteTool()
        engine.bind_tool_collection(ToolCollection(DataIngestFetchTool()))
        return engine


skill_creation_service = SkillCreationService()
