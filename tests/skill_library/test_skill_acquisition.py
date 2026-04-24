import json
from pathlib import Path

import pytest

from modules.data_ingest.skill_registry.acquisition_service import SkillAcquisitionService
from modules.data_ingest.skill_registry.creation_service import SkillCreationService
from modules.data_ingest.skill_registry.factory import SkillFactory
from modules.data_ingest.skill_registry.registry import LocalSkillLibrary
from modules.data_ingest.skill_registry.sources.local import LocalSkillSource
from modules.orchestration.runtime.tools.base import ToolResult
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.skill_registry import SkillFirstLevelAcquireTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
from shared.schemas.skill_acquisition import (
    SkillAcquisitionResult,
    SkillAcquisitionStage,
    SkillAcquisitionStatus,
)
from shared.schemas.skill_source import (
    EligibilityCheckSchema,
    InspectResultSchema,
    InstallResultSchema,
    SearchResultItem,
    SearchResultSchema,
    SkillSourceState,
    SkillSourceType,
)


class FakeSourceManager:
    def __init__(self, sources):
        self.sources = sources

    def get_source(self, source_type):
        return self.sources[SkillSourceType(source_type)]


class FakeRemoteSource:
    def __init__(self, *, library, items=None, install_blocked=False):
        self.library = library
        self.items = items or []
        self.install_blocked = install_blocked
        self.search_calls = 0
        self.install_calls = 0
        self.source_type = SkillSourceType.SKILLHUB

    async def search(self, query: str, limit: int = 5, **kwargs):
        self.search_calls += 1
        return SearchResultSchema(query=query, items=self.items[:limit], meta={})

    async def inspect(self, source_ref: str, **kwargs):
        return InspectResultSchema(
            source_type=self.source_type,
            source_ref=source_ref,
            name="Fake Remote",
            description="Fake remote skill",
            state=SkillSourceState.INSTALLABLE,
        )

    async def install(self, source_ref: str, **kwargs):
        self.install_calls += 1
        if self.install_blocked:
            return InstallResultSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                skill_id="",
                installed_path="",
                state=SkillSourceState.BLOCKED,
                error="deterministic install blocked",
            )

        factory = SkillFactory(self.library)
        bundle = factory.build_skill_bundle(
            platform=kwargs.get("platform", "weather"),
            category=kwargs.get("category", "forecast"),
            description="Remote installed weather forecast skill",
            name="Remote Weather Skill",
            capabilities={
                "domains": ["weather"],
                "resources": ["forecast"],
                "intents": ["search"],
                "executable_modes": ["single_skill_run"],
            },
            source_type=self.source_type.value,
            source_ref=source_ref,
            installed_by="fake_remote",
        )
        manifest = self.library.register_bundle(
            bundle,
            source_type=self.source_type.value,
            source_ref=source_ref,
            installed_by="fake_remote",
            allow_overwrite=False,
        )
        return InstallResultSchema(
            source_type=self.source_type,
            source_ref=source_ref,
            skill_id=manifest.skill_id,
            installed_path=manifest.skill_dir or "",
            state=SkillSourceState.RUNNABLE,
        )

    async def check_eligibility(self, source_ref: str, **kwargs):
        return EligibilityCheckSchema(
            source_type=self.source_type,
            source_ref=source_ref,
            is_runnable=False,
            state=SkillSourceState.INSTALLABLE,
        )


def build_service(tmp_path, *, remote_source=None):
    library = LocalSkillLibrary(
        tmp_path / "skills" / "user",
        default_root=tmp_path / "skills" / "default",
    )
    local_source = LocalSkillSource(library)
    engine = SkillEngineExecuteTool()
    engine.bind_tool_collection(ToolCollection(DataIngestFetchTool()))
    creation_service = SkillCreationService(
        library=library,
        factory=SkillFactory(library),
        local_source=local_source,
        skill_engine=engine,
        allowed_roots=[library.root],
    )
    remote = remote_source or FakeRemoteSource(library=library)
    service = SkillAcquisitionService(
        library=library,
        local_source=local_source,
        source_manager=FakeSourceManager({SkillSourceType.SKILLHUB: remote}),
        creation_service=creation_service,
    )
    return service, library, remote


def create_local_skill(library, *, name="Local Weather Skill"):
    factory = SkillFactory(library)
    bundle = factory.build_skill_bundle(
        platform="weather",
        category="forecast",
        description="Local reusable weather forecast skill",
        name=name,
        capabilities={
            "domains": ["weather"],
            "resources": ["forecast"],
            "intents": ["search"],
            "executable_modes": ["single_skill_run"],
        },
    )
    return library.register_bundle(
        bundle,
        source_type="local_factory",
        source_ref="test",
        installed_by="test",
        allow_overwrite=False,
    )


def stages(result):
    return [step.stage for step in result.explanation]


@pytest.mark.asyncio
async def test_acquisition_returns_local_hit_without_remote_or_creation(tmp_path):
    service, library, remote = build_service(tmp_path)
    manifest = create_local_skill(library)

    result = await service.acquire_first_level_skill(
        {
            "query": "local reusable weather",
            "platform": "weather",
            "category": "forecast",
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.LOCAL_HIT
    assert result.skill_id == manifest.skill_id
    assert stages(result) == [SkillAcquisitionStage.LOCAL_HIT]
    assert remote.search_calls == 0
    assert remote.install_calls == 0


@pytest.mark.asyncio
async def test_acquisition_installs_remote_hit_after_local_miss(tmp_path):
    remote_item = SearchResultItem(
        source_type=SkillSourceType.SKILLHUB,
        source_ref="remote-weather",
        name="Remote Weather",
        description="Remote weather forecast skill",
        state=SkillSourceState.INSTALLABLE,
        metadata={"platform": "weather", "category": "forecast"},
    )
    remote = FakeRemoteSource(library=None, items=[remote_item])
    service, library, remote = build_service(tmp_path, remote_source=remote)
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "remote weather forecast",
            "platform": "weather",
            "category": "forecast",
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.REMOTE_INSTALL
    assert result.manifest is not None
    assert Path(result.installed_path).exists()
    assert stages(result) == [
        SkillAcquisitionStage.LOCAL_MISS,
        SkillAcquisitionStage.REMOTE_HIT,
        SkillAcquisitionStage.REMOTE_INSTALL,
    ]


@pytest.mark.asyncio
async def test_acquisition_falls_back_to_creation_after_remote_miss(tmp_path):
    service, _, _ = build_service(tmp_path)

    result = await service.acquire_first_level_skill(
        {
            "query": "new weather forecast need",
            "platform": "weather",
            "category": "forecast",
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK
    assert result.skill_id
    assert result.manifest is not None
    assert stages(result) == [
        SkillAcquisitionStage.LOCAL_MISS,
        SkillAcquisitionStage.REMOTE_MISS,
        SkillAcquisitionStage.LOCAL_CREATE_FALLBACK,
    ]


@pytest.mark.asyncio
async def test_acquisition_reports_blocked_remote_install_when_fallback_disabled(tmp_path):
    remote_item = SearchResultItem(
        source_type=SkillSourceType.SKILLHUB,
        source_ref="blocked-weather",
        name="Blocked Weather",
        description="Blocked install",
        state=SkillSourceState.INSTALLABLE,
        metadata={"platform": "weather", "category": "forecast"},
    )
    remote = FakeRemoteSource(library=None, items=[remote_item], install_blocked=True)
    service, library, remote = build_service(tmp_path, remote_source=remote)
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "blocked weather forecast",
            "platform": "weather",
            "category": "forecast",
            "remote_sources": ["skillhub"],
            "allow_create_fallback": False,
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    assert SkillAcquisitionStage.FAILURE in stages(result)
    assert "deterministic install blocked" in json.dumps(
        result.model_dump(mode="json"), ensure_ascii=False
    )


@pytest.mark.asyncio
async def test_acquisition_reports_creation_failure_with_bounded_details(tmp_path):
    service, _, _ = build_service(tmp_path)

    result = await service.acquire_first_level_skill(
        {
            "query": "cannot create without constraints",
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    assert result.failure == "No first-level skill could be acquired."
    assert SkillAcquisitionStage.FAILURE in stages(result)
    serialized = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    assert "Traceback" not in serialized


@pytest.mark.asyncio
async def test_runtime_tool_serializes_acquisition_result(monkeypatch):
    async def fake_acquire(request):
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.LOCAL_HIT,
            skill_id="weather_forecast_local",
            source_type=SkillSourceType.LOCAL,
            source_ref="weather_forecast_local",
            explanation=[
                {
                    "stage": "local_hit",
                    "reason": "test",
                    "source_type": "local",
                    "source_ref": "weather_forecast_local",
                }
            ],
        )

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.skill_registry.acquire_first_level_skill",
        fake_acquire,
    )

    result = await SkillFirstLevelAcquireTool().execute(query="weather")

    assert isinstance(result, ToolResult)
    assert result.success is True
    payload = json.loads(result.output)
    assert payload["status"] == "local_hit"
    assert payload["explanation"][0]["stage"] == "local_hit"
