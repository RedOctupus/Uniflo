from pathlib import Path

import pytest

from modules.skill_lifecycle.skill_registry.creation_service import SkillCreationService
from modules.skill_lifecycle.skill_registry.factory import SkillFactory
from modules.skill_lifecycle.skill_registry.registry import LocalSkillLibrary
from modules.skill_lifecycle.skill_registry.sources.local import LocalSkillSource
from modules.orchestration.runtime.tools.base import ToolResult
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
from shared.schemas.skill_creation import (
    SkillCreationFailure,
    SkillCreationRequest,
    SkillCreationResult,
    SkillCreationStage,
)
from shared.schemas.skill_manifest import SkillCapabilityManifest
from shared.schemas.skill_source import (
    EligibilityCheckSchema,
    SkillSourceState,
    SkillSourceType,
)


def build_service(tmp_path, *, skill_engine=None):
    library = LocalSkillLibrary(tmp_path / "skills" / "user", default_root=tmp_path / "skills" / "default")
    factory = SkillFactory(library)
    local_source = LocalSkillSource(library)
    bound_skill_engine = skill_engine or SkillEngineExecuteTool()
    if isinstance(bound_skill_engine, SkillEngineExecuteTool):
        bound_skill_engine.bind_tool_collection(ToolCollection(DataIngestFetchTool()))
    service = SkillCreationService(
        library=library,
        factory=factory,
        local_source=local_source,
        skill_engine=bound_skill_engine,
        allowed_roots=[library.root],
    )
    return service, library


def build_request(**overrides):
    payload = {
        "creation_mode": "controlled_template",
        "platform": "weather",
        "category": "forecast",
        "name": "Controlled Weather Sample",
        "description": "Controlled sample weather forecast skill",
        "adapter_name": "mock",
        "capabilities": SkillCapabilityManifest(
            domains=["weather"],
            resources=["forecast"],
            intents=["search"],
            executable_modes=["single_skill_run"],
        ),
        "verification_inputs": {"query": "Shanghai weather"},
    }
    payload.update(overrides)
    return SkillCreationRequest(**payload)


@pytest.mark.asyncio
async def test_creation_framework_returns_structured_success_and_executes(tmp_path):
    service, library = build_service(tmp_path)

    result = await service.create_skill(build_request())

    assert isinstance(result, SkillCreationResult)
    assert result.status == "created"
    assert result.manifest.platform == "weather"
    assert result.manifest.category == "forecast"
    assert result.manifest.capabilities is not None
    assert result.eligibility_check.is_runnable is True
    assert result.execution_verification.verified is True
    assert result.execution_verification.report_path
    assert Path(result.skill_path).exists()
    assert {Path(path).name for path in result.created_files} == {
        "SKILL.md",
        "skill.json",
        "manifest.json",
        "adapter_config.json",
    }

    manifests = {manifest.skill_id for manifest in library.list_manifests()}
    assert result.manifest.skill_id in manifests


@pytest.mark.asyncio
async def test_creation_framework_rejects_invalid_request(tmp_path):
    service, _ = build_service(tmp_path)

    result = await service.create_skill(
        {
            "creation_mode": "controlled_template",
            "platform": "weather",
            "category": "forecast",
            "name": "Invalid Sample",
            "description": "missing query",
            "adapter_name": "mock",
            "verification_inputs": {},
        }
    )

    assert isinstance(result, SkillCreationFailure)
    assert result.stage == SkillCreationStage.CONTRACT_VALIDATION_FAILED
    assert result.error_code == "INVALID_CREATION_REQUEST"


@pytest.mark.asyncio
async def test_creation_framework_rejects_duplicate_skill(tmp_path):
    service, _ = build_service(tmp_path)

    first = await service.create_skill(build_request())
    second = await service.create_skill(build_request())

    assert isinstance(first, SkillCreationResult)
    assert isinstance(second, SkillCreationFailure)
    assert second.stage == SkillCreationStage.REGISTRATION_FAILED


@pytest.mark.asyncio
async def test_creation_framework_reports_eligibility_failure(tmp_path, monkeypatch):
    service, _ = build_service(tmp_path)

    async def fake_check(_source_ref: str, **kwargs):
        return EligibilityCheckSchema(
            source_type=SkillSourceType.LOCAL,
            source_ref="fake_skill",
            is_runnable=False,
            state=SkillSourceState.BLOCKED,
            errors=["missing runtime"],
        )

    monkeypatch.setattr(service.local_source, "check_eligibility", fake_check)

    result = await service.create_skill(build_request(name="Eligibility Failure Sample"))

    assert isinstance(result, SkillCreationFailure)
    assert result.stage == SkillCreationStage.ELIGIBILITY_FAILED
    assert result.details["errors"] == ["missing runtime"]


@pytest.mark.asyncio
async def test_creation_framework_reports_execution_verification_failure(tmp_path):
    class FakeSkillEngine:
        async def execute(self, **kwargs):
            return ToolResult(
                success=False,
                status="failed",
                error="boom",
                error_summary="execution failed",
            )

    service, _ = build_service(tmp_path, skill_engine=FakeSkillEngine())

    result = await service.create_skill(build_request(name="Execution Failure Sample"))

    assert isinstance(result, SkillCreationFailure)
    assert result.stage == SkillCreationStage.EXECUTION_VERIFICATION_FAILED
    assert result.details["summary"] == "execution failed"


@pytest.mark.asyncio
async def test_creation_framework_rejects_uncontrolled_target_root(tmp_path):
    service, _ = build_service(tmp_path)

    result = await service.create_skill(
        build_request(target_root=str((tmp_path / "outside").resolve()), name="Outside Root Sample")
    )

    assert isinstance(result, SkillCreationFailure)
    assert result.stage == SkillCreationStage.CONTRACT_VALIDATION_FAILED
