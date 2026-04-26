from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from modules.audit_trace.store.run_store import RunStore
from modules.skill_lifecycle.skill_registry.registry import (
    LocalSkillLibrary,
    skill_library,
)
from modules.skill_lifecycle.skill_registry.sources.local import LocalSkillSource
from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
from shared.config.backend_config import PROJECT_ROOT
from shared.schemas.run import (
    ArtifactRef,
    ArtifactType,
    AuditRelationRef,
    AuditRelationType,
    Run,
    RunEventType,
    RunEventVisibility,
    RunStage,
    RunState,
    Shareability,
    SharedContext,
)
from shared.schemas.second_level_skill import (
    SecondLevelExecutionPolicyMode,
    SecondLevelFailureStage,
    SecondLevelFirstLevelSkillRef,
    SecondLevelInputContract,
    SecondLevelOutputContract,
    SecondLevelSourceRefs,
    SecondLevelSkillAssemblyRequest,
    SecondLevelSkillAssemblyResult,
    SecondLevelSkillDefinition,
    SecondLevelSkillExecutionRequest,
    SecondLevelSkillExecutionResult,
    SecondLevelSkillFailure,
    SecondLevelSkillStatus,
)
from shared.schemas.skill_acquisition import SkillAcquisitionStatus
from shared.schemas.skill_manifest import SkillManifest


SECOND_LEVEL_SKILLS_ROOT = PROJECT_ROOT / "skills" / "second_level"


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SecondLevelSkillService:
    def __init__(
        self,
        *,
        library: LocalSkillLibrary | None = None,
        local_source: LocalSkillSource | None = None,
        skill_engine: SkillEngineExecuteTool | None = None,
        store: RunStore | None = None,
        root: Path | None = None,
    ) -> None:
        self.library = library or skill_library
        self.local_source = local_source or LocalSkillSource(self.library)
        self.skill_engine = skill_engine or self._build_skill_engine()
        self.store = store or RunStore()
        self.root = root or SECOND_LEVEL_SKILLS_ROOT
        self.root.mkdir(parents=True, exist_ok=True)

    async def assemble(
        self, request: SecondLevelSkillAssemblyRequest | dict[str, Any]
    ) -> SecondLevelSkillAssemblyResult | SecondLevelSkillFailure:
        try:
            payload = (
                request
                if isinstance(request, SecondLevelSkillAssemblyRequest)
                else SecondLevelSkillAssemblyRequest(**request)
            )
            skill_sources = self._resolve_first_level_sources(payload)
        except (ValidationError, ValueError) as exc:
            return self._failure(
                stage=SecondLevelFailureStage.CONTRACT_VALIDATION_FAILED,
                error_code="INVALID_ASSEMBLY_REQUEST",
                message="Second-level assembly request is invalid.",
                details={"reason": self._safe_error(exc)},
                recoverable=True,
            )

        manifests: list[SkillManifest] = []
        refs: list[SecondLevelFirstLevelSkillRef] = []
        for source in skill_sources:
            validation = await self._validate_first_level_skill(source["skill_id"])
            if isinstance(validation, SecondLevelSkillFailure):
                return validation
            manifest = validation
            manifests.append(manifest)
            refs.append(
                SecondLevelFirstLevelSkillRef(
                    skill_id=manifest.skill_id,
                    name=manifest.name,
                    platform=manifest.platform,
                    category=manifest.category,
                    source_type=manifest.source_type,
                    source_ref=manifest.source_ref,
                    runnable=True,
                    acquisition_status=source.get("acquisition_status", ""),
                )
            )

        try:
            definition = self._build_definition(
                request=payload,
                refs=refs,
                acquisition_statuses=[
                    source.get("acquisition_status", "") for source in skill_sources
                ],
                acquisition_refs=[
                    source.get("acquisition_ref", "") for source in skill_sources
                ],
            )
            definition_path = self._save_definition(definition)
        except Exception as exc:
            return self._failure(
                stage=SecondLevelFailureStage.PERSISTENCE_FAILED,
                error_code="SECOND_LEVEL_PERSISTENCE_FAILED",
                message="Failed to persist second-level skill definition.",
                details={"reason": self._safe_error(exc)},
                recoverable=True,
            )

        return SecondLevelSkillAssemblyResult(
            definition=definition,
            definition_path=str(definition_path),
            first_level_manifest=manifests[0],
            first_level_manifests=manifests,
        )

    def load(self, second_level_skill_id: str) -> SecondLevelSkillDefinition:
        path = self._definition_path(second_level_skill_id)
        payload = json.loads(path.read_text(encoding="utf-8"))
        return SecondLevelSkillDefinition.model_validate(payload)

    async def execute(
        self, request: SecondLevelSkillExecutionRequest | dict[str, Any]
    ) -> SecondLevelSkillExecutionResult | SecondLevelSkillFailure:
        run: Run | None = None
        try:
            payload = (
                request
                if isinstance(request, SecondLevelSkillExecutionRequest)
                else SecondLevelSkillExecutionRequest(**request)
            )
        except (ValidationError, ValueError) as exc:
            return self._failure(
                stage=SecondLevelFailureStage.CONTRACT_VALIDATION_FAILED,
                error_code="INVALID_EXECUTION_REQUEST",
                message="Second-level execution request is invalid.",
                details={"reason": self._safe_error(exc)},
                recoverable=True,
            )

        try:
            definition = self.load(payload.second_level_skill_id)
        except Exception as exc:
            return self._failure(
                stage=SecondLevelFailureStage.DEFINITION_LOAD_FAILED,
                error_code="SECOND_LEVEL_DEFINITION_NOT_FOUND",
                message="Second-level skill definition could not be loaded.",
                details={"reason": self._safe_error(exc)},
                recoverable=True,
            )

        if definition.status != SecondLevelSkillStatus.ACTIVE:
            return self._failure(
                stage=SecondLevelFailureStage.DEFINITION_LOAD_FAILED,
                error_code="SECOND_LEVEL_DEFINITION_INACTIVE",
                message="Second-level skill definition is not active.",
                details={"status": definition.status.value},
                recoverable=True,
            )

        missing_inputs = [
            key for key in definition.input_contract.required if key not in payload.inputs
        ]
        if missing_inputs:
            return self._failure(
                stage=SecondLevelFailureStage.INPUT_VALIDATION_FAILED,
                error_code="SECOND_LEVEL_INPUT_MISMATCH",
                message="Second-level execution inputs do not satisfy the input contract.",
                details={"missing_inputs": missing_inputs},
                recoverable=True,
            )

        first_refs = list(definition.first_level_skill_refs)
        run = self._create_execution_run(definition, payload, first_refs)
        step_summaries: list[dict[str, Any]] = []
        report_paths: list[str] = []
        for index, first_ref in enumerate(first_refs, start=1):
            try:
                result = await self.skill_engine.execute(
                    skill_id=first_ref.skill_id,
                    inputs=payload.inputs,
                    run_id=f"{run.run_id}_first_level_{index}",
                )
            except Exception as exc:
                return self._mark_run_failed(
                    run,
                    stage=SecondLevelFailureStage.EXECUTION_FAILED,
                    error_code="FIRST_LEVEL_EXECUTION_EXCEPTION",
                    message="Underlying first-level skill execution failed safely.",
                    details={
                        "skill_id": first_ref.skill_id,
                        "reason": self._safe_error(exc),
                    },
                )

            if not result.success:
                return self._mark_run_failed(
                    run,
                    stage=SecondLevelFailureStage.EXECUTION_FAILED,
                    error_code="FIRST_LEVEL_EXECUTION_FAILED",
                    message="Underlying first-level skill execution failed safely.",
                    details={
                        "skill_id": first_ref.skill_id,
                        "status": result.status or "failed",
                        "summary": self._bounded(result.error_summary or result.error),
                    },
                )

            summary = self._summarize_output(result.output)
            summary["first_level_skill_id"] = first_ref.skill_id
            summary["order"] = index
            step_summaries.append(summary)
            report_path = str(summary.get("result_path") or "")
            if report_path:
                report_paths.append(report_path)

        output_summary = {
            "success": True,
            "summary": f"Finished {len(step_summaries)} first-level skill execution(s), success=True",
            "first_level_results": step_summaries,
        }
        report_path = report_paths[0] if report_paths else ""
        try:
            artifact, relations = self._record_artifact_and_relations(
                run=run,
                definition=definition,
                first_refs=first_refs,
                output_summary=output_summary,
                report_path=report_path,
            )
        except Exception as exc:
            return self._mark_run_failed(
                run,
                stage=SecondLevelFailureStage.AUDIT_WRITE_FAILED,
                error_code="SECOND_LEVEL_AUDIT_WRITE_FAILED",
                message="Second-level execution completed but audit evidence could not be written.",
                details={"reason": self._safe_error(exc)},
            )

        run.status = RunState.completed
        run.stage = RunStage.done
        run.result_summary = output_summary
        run.artifact_refs = [artifact.artifact_id]
        run.finished_at = utc_now()
        run.updated_at = run.finished_at
        self.store.update_run(run)
        self.store.append_run_event(
            f"evt_{uuid.uuid4().hex[:12]}",
            run.run_id,
            RunEventType.artifact_created.value,
            stage=RunStage.done.value,
            state=RunState.completed.value,
            payload={"artifact_id": artifact.artifact_id},
            visibility=RunEventVisibility.audit.value,
        )
        self.store.append_run_event(
            f"evt_{uuid.uuid4().hex[:12]}",
            run.run_id,
            RunEventType.run_completed.value,
            stage=RunStage.done.value,
            state=RunState.completed.value,
            payload={"second_level_skill_id": definition.second_level_skill_id},
            visibility=RunEventVisibility.audit.value,
        )

        return SecondLevelSkillExecutionResult(
            second_level_skill_id=definition.second_level_skill_id,
            run_id=run.run_id,
            first_level_skill_id=first_refs[0].skill_id if first_refs else "",
            first_level_skill_ids=[ref.skill_id for ref in first_refs],
            artifact_refs=[artifact],
            audit_relation_refs=relations,
            output_summary=output_summary,
            skill_execution_report_path=report_path,
            skill_execution_report_paths=report_paths,
        )

    def _resolve_first_level_sources(
        self, request: SecondLevelSkillAssemblyRequest
    ) -> list[dict[str, str]]:
        sources = [
            {"skill_id": item, "acquisition_status": "", "acquisition_ref": ""}
            for item in request.first_level_skill_ids
            if item
        ]
        acquisition_results = list(request.acquisition_results)
        if request.acquisition_result is not None:
            acquisition_results.append(request.acquisition_result)
        for result in acquisition_results:
            if result.status not in {
                SkillAcquisitionStatus.LOCAL_HIT,
                SkillAcquisitionStatus.REMOTE_INSTALL,
                SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK,
            }:
                raise ValueError("acquisition_result must be a successful runnable result")
            if result.skill_id:
                sources.append(
                    {
                        "skill_id": result.skill_id,
                        "acquisition_status": result.status.value,
                        "acquisition_ref": result.source_ref or result.skill_id,
                    }
                )
        deduped: list[dict[str, str]] = []
        seen: dict[str, dict[str, str]] = {}
        for source in sources:
            skill_id = source["skill_id"]
            if skill_id in seen:
                existing = seen[skill_id]
                if source.get("acquisition_status") and not existing.get(
                    "acquisition_status"
                ):
                    existing["acquisition_status"] = source["acquisition_status"]
                if source.get("acquisition_ref") and not existing.get("acquisition_ref"):
                    existing["acquisition_ref"] = source["acquisition_ref"]
                continue
            deduped.append(source)
            seen[skill_id] = source
        expected = request.execution_policy.expected_first_level_skill_count
        if len(deduped) != expected:
            raise ValueError(
                f"P2-3 assembly requires exactly {expected} explicit first-level skill ref(s)"
            )
        return deduped

    async def _validate_first_level_skill(
        self, skill_id: str
    ) -> SkillManifest | SecondLevelSkillFailure:
        try:
            manifest = self.library.get_manifest(skill_id)
            self.library.load_bundle(skill_id)
        except Exception as exc:
            return self._failure(
                stage=SecondLevelFailureStage.FIRST_LEVEL_VALIDATION_FAILED,
                error_code="FIRST_LEVEL_SKILL_NOT_FOUND",
                message="Referenced first-level skill could not be loaded.",
                details={"skill_id": skill_id, "reason": self._safe_error(exc)},
                recoverable=True,
            )
        eligibility = await self.local_source.check_eligibility(skill_id)
        if not eligibility.is_runnable:
            return self._failure(
                stage=SecondLevelFailureStage.FIRST_LEVEL_VALIDATION_FAILED,
                error_code="FIRST_LEVEL_SKILL_NOT_RUNNABLE",
                message="Referenced first-level skill is not runnable.",
                details={
                    "skill_id": skill_id,
                    "errors": eligibility.errors,
                    "missing_dependencies": eligibility.missing_dependencies,
                },
                recoverable=True,
            )
        return manifest

    def _build_definition(
        self,
        *,
        request: SecondLevelSkillAssemblyRequest,
        refs: list[SecondLevelFirstLevelSkillRef],
        acquisition_statuses: list[str],
        acquisition_refs: list[str],
    ) -> SecondLevelSkillDefinition:
        second_level_skill_id = f"sls_{uuid.uuid4().hex[:12]}"
        now = utc_now()
        return SecondLevelSkillDefinition(
            second_level_skill_id=second_level_skill_id,
            name=request.name,
            description=request.description,
            user_goal=request.user_goal,
            intent=request.intent,
            first_level_skill_refs=refs,
            input_contract=request.input_contract or SecondLevelInputContract(),
            output_contract=request.output_contract or SecondLevelOutputContract(),
            execution_policy=request.execution_policy,
            source_refs=SecondLevelSourceRefs(
                source_run_id=request.source_run_id,
                source_acquisition_status=",".join(
                    item for item in acquisition_statuses if item
                ),
                source_acquisition_ref=",".join(item for item in acquisition_refs if item),
                source_acquisition_refs=[
                    {"status": status, "ref": ref}
                    for status, ref in zip(acquisition_statuses, acquisition_refs)
                    if status or ref
                ],
                assembly_goal=request.user_goal,
            ),
            created_at=now,
            updated_at=now,
            created_by=request.created_by or "system",
            status=SecondLevelSkillStatus.ACTIVE,
        )

    def _save_definition(self, definition: SecondLevelSkillDefinition) -> Path:
        target_dir = self.root / definition.second_level_skill_id
        if target_dir.exists():
            raise ValueError("second-level skill definition already exists")
        target_dir.mkdir(parents=True, exist_ok=False)
        path = target_dir / "definition.json"
        path.write_text(definition.model_dump_json(indent=2), encoding="utf-8")
        return path

    def _definition_path(self, second_level_skill_id: str) -> Path:
        safe_id = Path(second_level_skill_id).name
        return self.root / safe_id / "definition.json"

    def _create_execution_run(
        self,
        definition: SecondLevelSkillDefinition,
        request: SecondLevelSkillExecutionRequest,
        first_refs: list[SecondLevelFirstLevelSkillRef],
    ) -> Run:
        now = utc_now()
        run = Run(
            run_id=f"run_{uuid.uuid4().hex}",
            entry_type="second_level_skill_execution",
            second_level_skill_id=definition.second_level_skill_id,
            user_id=request.user_id,
            source_job_id=request.source_run_id or definition.source_refs.source_run_id,
            goal=definition.user_goal,
            status=RunState.running,
            stage=RunStage.subagent_execute,
            shared_context=SharedContext(
                goal=definition.user_goal,
                used_skills=[ref.skill_id for ref in first_refs],
                data_ingest_sources=[
                    ref.source_type for ref in first_refs if ref.source_type
                ],
            ),
            started_at=now,
            updated_at=now,
        )
        self.store.create_run(run)
        self.store.append_run_event(
            f"evt_{uuid.uuid4().hex[:12]}",
            run.run_id,
            RunEventType.execution_started.value,
            stage=run.stage.value,
            state=run.status.value,
            payload={
                "second_level_skill_id": definition.second_level_skill_id,
                "first_level_skill_ids": [ref.skill_id for ref in first_refs],
            },
            visibility=RunEventVisibility.audit.value,
        )
        return run

    def _record_artifact_and_relations(
        self,
        *,
        run: Run,
        definition: SecondLevelSkillDefinition,
        first_refs: list[SecondLevelFirstLevelSkillRef],
        output_summary: dict[str, Any],
        report_path: str,
    ) -> tuple[ArtifactRef, list[AuditRelationRef]]:
        artifact = ArtifactRef(
            artifact_id=f"art_{uuid.uuid4().hex[:12]}",
            run_id=run.run_id,
            artifact_type=ArtifactType.result,
            title=f"Second-level skill result: {definition.name}",
            content_ref=report_path or f"run://{run.run_id}/result_summary",
            shareability=Shareability.shareable_summary,
        )
        relations = [
            AuditRelationRef(
                relation_id=f"rel_{uuid.uuid4().hex[:12]}",
                run_id=run.run_id,
                from_type="run",
                from_id=run.run_id,
                to_type="second_level_skill",
                to_id=definition.second_level_skill_id,
                relation_type=AuditRelationType.uses_skill,
            ),
            AuditRelationRef(
                relation_id=f"rel_{uuid.uuid4().hex[:12]}",
                run_id=run.run_id,
                from_type="run",
                from_id=run.run_id,
                to_type="artifact",
                to_id=artifact.artifact_id,
                relation_type=AuditRelationType.produced_artifact,
            ),
        ]
        for first_ref in first_refs:
            relations.append(
                AuditRelationRef(
                    relation_id=f"rel_{uuid.uuid4().hex[:12]}",
                    run_id=run.run_id,
                    from_type="second_level_skill",
                    from_id=definition.second_level_skill_id,
                    to_type="first_level_skill",
                    to_id=first_ref.skill_id,
                    relation_type=AuditRelationType.uses_skill,
                )
            )
        if definition.source_refs.source_run_id:
            relations.append(
                AuditRelationRef(
                    relation_id=f"rel_{uuid.uuid4().hex[:12]}",
                    run_id=run.run_id,
                    from_type="second_level_skill",
                    from_id=definition.second_level_skill_id,
                    to_type="source_run",
                    to_id=definition.source_refs.source_run_id,
                    relation_type=AuditRelationType.created_by,
                )
            )
        acquisition_refs = definition.source_refs.source_acquisition_refs
        if not acquisition_refs and definition.source_refs.source_acquisition_ref:
            acquisition_refs = [
                {
                    "status": definition.source_refs.source_acquisition_status,
                    "ref": definition.source_refs.source_acquisition_ref,
                }
            ]
        for acquisition_ref in acquisition_refs:
            ref_id = acquisition_ref.get("ref") or ""
            if not ref_id:
                continue
            relations.append(
                AuditRelationRef(
                    relation_id=f"rel_{uuid.uuid4().hex[:12]}",
                    run_id=run.run_id,
                    from_type="second_level_skill",
                    from_id=definition.second_level_skill_id,
                    to_type="skill_acquisition",
                    to_id=ref_id,
                    relation_type=AuditRelationType.created_by,
                )
            )
        self.store.save_artifact_ref(artifact)
        self.store.save_audit_relation_refs(relations)
        return artifact, relations

    def _mark_run_failed(
        self,
        run: Run,
        *,
        stage: SecondLevelFailureStage,
        error_code: str,
        message: str,
        details: dict[str, Any],
    ) -> SecondLevelSkillFailure:
        run.status = RunState.failed
        run.stage = RunStage.done
        run.result_summary = {"error_code": error_code, "message": message}
        run.finished_at = utc_now()
        run.updated_at = run.finished_at
        self.store.update_run(run)
        self.store.append_run_event(
            f"evt_{uuid.uuid4().hex[:12]}",
            run.run_id,
            RunEventType.run_failed.value,
            stage=run.stage.value,
            state=run.status.value,
            payload={"error_code": error_code, "message": message},
            visibility=RunEventVisibility.audit.value,
        )
        return self._failure(
            stage=stage,
            error_code=error_code,
            message=message,
            details=details,
            recoverable=True,
            run_id=run.run_id,
        )

    @staticmethod
    def _summarize_output(output: Any) -> dict[str, Any]:
        try:
            payload = json.loads(str(output))
            if isinstance(payload, dict):
                return {
                    "result_path": str(payload.get("result_path") or ""),
                    "run_id": str(payload.get("run_id") or ""),
                    "success": bool(payload.get("success", True)),
                    "summary": str(payload.get("summary") or "")[:240],
                    "steps": payload.get("steps", [])[:3],
                }
        except Exception:
            pass
        return {"summary": str(output or "")[:500]}

    @staticmethod
    def _failure(
        *,
        stage: SecondLevelFailureStage,
        error_code: str,
        message: str,
        details: dict[str, Any],
        recoverable: bool,
        run_id: str | None = None,
    ) -> SecondLevelSkillFailure:
        bounded_details = {
            key: SecondLevelSkillService._bounded(value)
            for key, value in details.items()
        }
        return SecondLevelSkillFailure(
            stage=stage,
            error_code=error_code,
            message=message,
            details=bounded_details,
            recoverable=recoverable,
            run_id=run_id,
        )

    @staticmethod
    def _safe_error(exc: Exception) -> str:
        return str(exc).splitlines()[0][:240]

    @staticmethod
    def _bounded(value: Any) -> Any:
        if isinstance(value, str):
            return value.splitlines()[0][:240]
        if isinstance(value, list):
            return value[:10]
        if isinstance(value, dict):
            return {str(k)[:80]: SecondLevelSkillService._bounded(v) for k, v in value.items()}
        return value

    @staticmethod
    def _build_skill_engine() -> SkillEngineExecuteTool:
        engine = SkillEngineExecuteTool()
        engine.bind_tool_collection(ToolCollection(DataIngestFetchTool(), CommandExecute()))
        return engine


second_level_skill_service = SecondLevelSkillService()
