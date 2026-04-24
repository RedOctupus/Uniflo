import importlib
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


class SpyLocalSkillSource(LocalSkillSource):
    def __init__(self, library):
        super().__init__(library)
        self.search_calls = 0
        self.eligibility_calls = 0

    async def search(self, query: str, limit: int = 5, **kwargs):
        self.search_calls += 1
        return await super().search(query, limit=limit, **kwargs)

    async def check_eligibility(self, source_ref: str, **kwargs):
        self.eligibility_calls += 1
        return await super().check_eligibility(source_ref, **kwargs)


class CountingCreationService:
    def __init__(self, delegate):
        self.delegate = delegate
        self.calls = 0

    async def create_skill(self, request):
        self.calls += 1
        return await self.delegate.create_skill(request)


class FakeRemoteSource:
    def __init__(
        self,
        *,
        library,
        items=None,
        install_blocked=False,
        source_type=SkillSourceType.SKILLHUB,
    ):
        self.library = library
        self.items = items or []
        self.install_blocked = install_blocked
        self.search_calls = 0
        self.install_calls = 0
        self.inspect_calls = 0
        self.source_type = source_type

    async def search(self, query: str, limit: int = 5, **kwargs):
        self.search_calls += 1
        return SearchResultSchema(query=query, items=self.items[:limit], meta={})

    async def inspect(self, source_ref: str, **kwargs):
        self.inspect_calls += 1
        for item in self.items:
            if item.source_ref == source_ref:
                return InspectResultSchema(
                    source_type=self.source_type,
                    source_ref=item.source_ref,
                    name=item.name,
                    description=item.description,
                    state=SkillSourceState.INSTALLABLE,
                    metadata=item.metadata,
                )
        return InspectResultSchema(
            source_type=self.source_type,
            source_ref=source_ref,
            name="Fake Remote",
            description="Fake remote skill",
            state=SkillSourceState.INSTALLABLE,
            metadata={"platform": "weather", "category": "forecast"},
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


def remote_weather_item(source_ref="remote-weather"):
    return SearchResultItem(
        source_type=SkillSourceType.SKILLHUB,
        source_ref=source_ref,
        name="Remote Weather",
        description="Remote weather forecast skill",
        state=SkillSourceState.INSTALLABLE,
        metadata={"platform": "weather", "category": "forecast"},
    )


def build_service(tmp_path, *, remote_source=None):
    library = LocalSkillLibrary(
        tmp_path / "skills" / "user",
        default_root=tmp_path / "skills" / "default",
    )
    local_source = SpyLocalSkillSource(library)
    engine = SkillEngineExecuteTool()
    engine.bind_tool_collection(ToolCollection(DataIngestFetchTool()))
    real_creation_service = SkillCreationService(
        library=library,
        factory=SkillFactory(library),
        local_source=local_source,
        skill_engine=engine,
        allowed_roots=[library.root],
    )
    creation_service = CountingCreationService(real_creation_service)
    remote = remote_source or FakeRemoteSource(library=library)
    service = SkillAcquisitionService(
        library=library,
        local_source=local_source,
        source_manager=FakeSourceManager({SkillSourceType.SKILLHUB: remote}),
        creation_service=creation_service,
    )
    return service, library, local_source, remote, creation_service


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
async def test_local_only_natural_language_hit_disables_remote_and_create(tmp_path):
    service, library, local, remote, creation = build_service(tmp_path)
    manifest = create_local_skill(library)

    result = await service.acquire_first_level_skill(
        {
            "query": "我想查询某个城市未来几天的天气预报",
            "allow_local_search": True,
            "allow_remote_search": False,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.LOCAL_HIT
    assert result.skill_id == manifest.skill_id
    assert stages(result) == [SkillAcquisitionStage.LOCAL_HIT]
    assert local.search_calls > 0
    assert remote.search_calls == 0
    assert remote.install_calls == 0
    assert creation.calls == 0


@pytest.mark.asyncio
async def test_remote_only_requires_confirmation_then_installs(tmp_path):
    remote = FakeRemoteSource(library=None, items=[remote_weather_item()])
    service, library, local, remote, creation = build_service(tmp_path, remote_source=remote)
    remote.library = library

    pending = await service.acquire_first_level_skill(
        {
            "query": "我想查询某个城市未来几天的天气预报",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
        }
    )

    assert pending.status == SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED
    assert pending.pending_remote_candidate is not None
    assert stages(pending) == [
        SkillAcquisitionStage.LOCAL_DISABLED,
        SkillAcquisitionStage.REMOTE_HIT,
        SkillAcquisitionStage.REMOTE_CONFIRMATION_REQUIRED,
    ]
    assert local.search_calls == 0
    assert remote.search_calls == 1
    assert remote.install_calls == 0
    assert creation.calls == 0

    confirmed = await service.acquire_first_level_skill(
        {
            "query": "我想查询某个城市未来几天的天气预报",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": pending.pending_remote_candidate.source_ref,
        }
    )

    assert confirmed.status == SkillAcquisitionStatus.REMOTE_INSTALL
    assert confirmed.manifest is not None
    assert Path(confirmed.installed_path).exists()
    assert SkillAcquisitionStage.REMOTE_INSTALL in stages(confirmed)
    assert remote.install_calls == 1


@pytest.mark.asyncio
async def test_create_only_skips_local_and_remote(tmp_path):
    service, _, local, remote, creation = build_service(tmp_path)

    result = await service.acquire_first_level_skill(
        {
            "query": "我想查询某个城市未来几天的天气预报",
            "allow_local_search": False,
            "allow_remote_search": False,
            "allow_create_fallback": True,
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK
    assert stages(result) == [
        SkillAcquisitionStage.LOCAL_DISABLED,
        SkillAcquisitionStage.REMOTE_DISABLED,
        SkillAcquisitionStage.LOCAL_CREATE_FALLBACK,
    ]
    assert local.search_calls == 0
    assert remote.search_calls == 0
    assert remote.install_calls == 0
    assert creation.calls == 1


@pytest.mark.asyncio
async def test_local_remote_local_miss_then_remote_pending_and_confirm(tmp_path):
    remote = FakeRemoteSource(library=None, items=[remote_weather_item()])
    service, library, local, remote, creation = build_service(tmp_path, remote_source=remote)
    remote.library = library

    pending = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": True,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
        }
    )

    assert pending.status == SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED
    assert stages(pending) == [
        SkillAcquisitionStage.LOCAL_MISS,
        SkillAcquisitionStage.REMOTE_HIT,
        SkillAcquisitionStage.REMOTE_CONFIRMATION_REQUIRED,
    ]
    assert local.search_calls > 0
    assert remote.install_calls == 0

    confirmed = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": True,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "remote-weather",
        }
    )
    assert confirmed.status == SkillAcquisitionStatus.REMOTE_INSTALL


@pytest.mark.asyncio
async def test_local_create_local_miss_then_controlled_creation(tmp_path):
    service, _, _, remote, creation = build_service(tmp_path)

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": True,
            "allow_remote_search": False,
            "allow_create_fallback": True,
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK
    assert stages(result) == [
        SkillAcquisitionStage.LOCAL_MISS,
        SkillAcquisitionStage.REMOTE_DISABLED,
        SkillAcquisitionStage.LOCAL_CREATE_FALLBACK,
    ]
    assert remote.search_calls == 0
    assert creation.calls == 1


@pytest.mark.asyncio
async def test_remote_create_remote_miss_reject_and_install_failure_fallback(tmp_path):
    service, _, local, remote, creation = build_service(tmp_path)

    miss = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": True,
            "remote_sources": ["skillhub"],
        }
    )
    assert miss.status == SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK
    assert stages(miss) == [
        SkillAcquisitionStage.LOCAL_DISABLED,
        SkillAcquisitionStage.REMOTE_MISS,
        SkillAcquisitionStage.LOCAL_CREATE_FALLBACK,
    ]
    assert local.search_calls == 0
    assert creation.calls == 1

    remote_reject = FakeRemoteSource(library=None, items=[remote_weather_item("reject-me")])
    service2, library2, _, remote_reject, creation2 = build_service(
        tmp_path / "reject", remote_source=remote_reject
    )
    remote_reject.library = library2
    rejected = await service2.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": True,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "reject",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "reject-me",
        }
    )
    assert rejected.status == SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK
    assert stages(rejected) == [
        SkillAcquisitionStage.REMOTE_INSTALL_REJECTED,
        SkillAcquisitionStage.LOCAL_CREATE_FALLBACK,
    ]
    assert remote_reject.install_calls == 0
    assert creation2.calls == 1

    blocked_remote = FakeRemoteSource(
        library=None, items=[remote_weather_item("blocked")], install_blocked=True
    )
    service3, library3, _, blocked_remote, creation3 = build_service(
        tmp_path / "blocked", remote_source=blocked_remote
    )
    blocked_remote.library = library3
    fallback = await service3.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": True,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "blocked",
        }
    )
    assert fallback.status == SkillAcquisitionStatus.LOCAL_CREATE_FALLBACK
    assert SkillAcquisitionStage.FAILURE in stages(fallback)
    assert SkillAcquisitionStage.LOCAL_CREATE_FALLBACK in stages(fallback)
    assert blocked_remote.install_calls == 1
    assert creation3.calls == 1


@pytest.mark.asyncio
async def test_all_enabled_short_circuits_on_local_hit(tmp_path):
    service, library, _, remote, creation = build_service(tmp_path)
    create_local_skill(library)

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "allow_local_search": True,
            "allow_remote_search": True,
            "allow_create_fallback": True,
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.LOCAL_HIT
    assert stages(result) == [SkillAcquisitionStage.LOCAL_HIT]
    assert remote.search_calls == 0
    assert creation.calls == 0


@pytest.mark.asyncio
async def test_bounded_failure_when_enabled_paths_cannot_produce_skill(tmp_path):
    service, _, local, remote, creation = build_service(tmp_path)

    result = await service.acquire_first_level_skill(
        {
            "query": "unclassifiable request",
            "allow_local_search": False,
            "allow_remote_search": False,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    assert stages(result) == [
        SkillAcquisitionStage.LOCAL_DISABLED,
        SkillAcquisitionStage.REMOTE_DISABLED,
        SkillAcquisitionStage.CREATE_DISABLED,
        SkillAcquisitionStage.FAILURE,
    ]
    assert local.search_calls == 0
    assert remote.search_calls == 0
    assert remote.install_calls == 0
    assert creation.calls == 0
    serialized = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    assert "Traceback" not in serialized


@pytest.mark.asyncio
async def test_runtime_tool_serializes_switches_and_confirmation(monkeypatch):
    seen = {}

    async def fake_acquire(request):
        seen.update(request)
        return SkillAcquisitionResult(
            status=SkillAcquisitionStatus.REMOTE_CONFIRMATION_REQUIRED,
            source_type=SkillSourceType.SKILLHUB,
            source_ref="remote-weather",
            explanation=[
                {
                    "stage": "remote_confirmation_required",
                    "reason": "test",
                    "source_type": "skillhub",
                    "source_ref": "remote-weather",
                }
            ],
        )

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.skill_registry.acquire_first_level_skill",
        fake_acquire,
    )

    result = await SkillFirstLevelAcquireTool().execute(
        query="weather",
        allow_local_search=False,
        allow_remote_search=True,
        allow_create_fallback=False,
        remote_confirmation="confirm",
        confirmed_source_type="skillhub",
        confirmed_source_ref="remote-weather",
    )

    assert isinstance(result, ToolResult)
    assert result.success is True
    payload = json.loads(result.output)
    assert payload["status"] == "remote_confirmation_required"
    assert seen["allow_local_search"] is False
    assert seen["allow_remote_search"] is True
    assert seen["allow_create_fallback"] is False
    assert seen["remote_confirmation"] == "confirm"
    assert seen["confirmed_source_type"] == "skillhub"
    assert seen["confirmed_source_ref"] == "remote-weather"


def test_import_startup_boundaries():
    importlib.import_module("modules.orchestration.runtime.tools.skill_registry")
    importlib.import_module("apps.api.main")
