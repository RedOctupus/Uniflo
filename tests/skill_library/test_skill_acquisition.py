import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules.skill_lifecycle.skill_registry.acquisition_service import SkillAcquisitionService
from modules.skill_lifecycle.skill_registry.creation_service import SkillCreationService
from modules.skill_lifecycle.skill_registry.factory import SkillFactory
from modules.skill_lifecycle.skill_registry.registry import LocalSkillLibrary
from shared.config.backend_config import PROJECT_ROOT
from modules.skill_lifecycle.skill_registry.sources.local import LocalSkillSource
from modules.skill_lifecycle.skill_registry.usability import SkillUsabilityVerifier
from modules.orchestration.runtime.tools.base import ToolResult
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.skill_registry import SkillFirstLevelAcquireTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
from modules.orchestration.skill_runtime.llm_agent_policy import set_test_policy_fake
from shared.schemas.llm_agent_policy import PolicyTask
from shared.schemas.skill_acquisition import (
    SkillAcquisitionNeed,
    SkillAcquisitionRequest,
    SkillAcquisitionResult,
    SkillAcquisitionStage,
    SkillAcquisitionStatus,
)
from shared.schemas.skill_creation import SkillCreationFailure, SkillCreationStage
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


@pytest.mark.asyncio
async def test_acquisition_verification_inputs_use_policy_mapping():
    service = SkillAcquisitionService()
    request = SkillAcquisitionRequest(query="weather for 上海 tomorrow")
    need = SkillAcquisitionNeed(
        original_query=request.query,
        normalized_query=request.query,
        platform="weather",
        category="forecast",
        constraints={},
    )

    def fake_policy(_context):
        return {
            "normalized_inputs": {
                "query": "weather for Shanghai tomorrow",
                "location": "Shanghai",
                "date_range": "tomorrow",
            },
            "field_sources": [
                {
                    "field": "location",
                    "value_summary": "Shanghai",
                    "source_type": "user_text",
                    "confidence": 0.9,
                }
            ],
            "missing_inputs": [],
            "schema_errors": [],
            "confidence": 0.9,
            "reason": "mapped acquisition verification input",
            "source": "llm_agent",
            "model_provider": "test-llm",
        }

    set_test_policy_fake(fake_policy)
    try:
        inputs = await service._verification_inputs_from_acquisition(request, need)
    finally:
        set_test_policy_fake(None)

    assert inputs["query"] == "weather for Shanghai tomorrow"
    assert inputs["location"] == "Shanghai"
    assert inputs["date_range"] == "tomorrow"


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
        skill_markdown=None,
        source_type=SkillSourceType.SKILLHUB,
    ):
        self.library = library
        self.items = items or []
        self.install_blocked = install_blocked
        self.skill_markdown = skill_markdown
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
        if self.skill_markdown is not None:
            bundle.skill_markdown = self.skill_markdown
        else:
            bundle.manifest.adapter_name = "command"
            bundle.skill_markdown = """---
name: "Remote Weather Skill"
description: "Remote installed weather forecast skill"
---

```bash
echo "weather forecast result"
```
"""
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


def build_service(tmp_path, *, remote_source=None, usability_verifier=None):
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
        usability_verifier=usability_verifier,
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


def create_local_life_travel_skill(library, *, name="Local Life Travel Data"):
    factory = SkillFactory(library)
    bundle = factory.build_skill_bundle(
        platform="meituan",
        category="attraction",
        description="Local runnable skill for hotels, restaurants, attractions, tickets, and travel recommendations.",
        name=name,
        capabilities={
            "domains": ["local_life", "travel"],
            "resources": ["hotel", "restaurant", "attraction", "ticket", "route"],
            "intents": ["search", "recommend"],
            "executable_modes": ["single_skill_run"],
        },
    )
    return library.register_bundle(
        bundle,
        source_type="local_factory",
        source_ref="travel_fixture",
        installed_by="test",
        allow_overwrite=False,
    )


def stages(result):
    return [step.stage for step in result.explanation]


class FakeSkillEngine:
    def __init__(self, *, success=True, output=None, error_summary="verification failed"):
        self.success = success
        self.output = output
        self.error_summary = error_summary
        self.calls = []

    async def execute(self, *, skill_markdown, inputs):
        self.calls.append({"skill_markdown": skill_markdown, "inputs": inputs})
        return SimpleNamespace(
            success=self.success,
            output=json.dumps(
                self.output
                if self.output is not None
                else {
                    "result_path": "/tmp/openuniflo-verification.json",
                    "steps": [{"output": "weather forecast result"}],
                }
            ),
            status="completed" if self.success else "failed",
            error_summary="" if self.success else self.error_summary,
            error="" if self.success else "safe bounded failure",
        )


class FakeCommandTool:
    def __init__(self, installed):
        self.installed = installed
        self.calls = []

    async def execute(self, command, **kwargs):
        self.calls.append(command)
        if command in {"npm install -g agent-browser", "agent-browser install"}:
            self.installed["agent-browser"] = True
        return SimpleNamespace(
            success=True,
            status="completed",
            output="ok",
            error="",
            error_summary="",
        )


class FailingCommandTool:
    def __init__(self):
        self.calls = []

    async def execute(self, command, **kwargs):
        self.calls.append(command)
        return SimpleNamespace(
            success=False,
            status="failed",
            output="",
            error="installer failed",
            error_summary="Dependency installation failed.",
        )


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
async def test_local_first_matching_uses_normalized_travel_capabilities(tmp_path):
    service, library, local, remote, creation = build_service(tmp_path)
    create_local_skill(library, name="Generic Weather Skill")
    travel_manifest = create_local_life_travel_skill(library)

    result = await service.acquire_first_level_skill(
        {
            "query": "上海两天亲子旅行，帮我找住得方便的酒店、吃饭、景点和门票推荐",
            "platform": "meituan",
            "category": "attraction",
            "allow_local_search": True,
            "allow_remote_search": True,
            "allow_create_fallback": True,
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.LOCAL_HIT
    assert result.skill_id == travel_manifest.skill_id
    assert result.skill_id != "meituan-travel"
    assert local.search_calls >= 1
    assert remote.search_calls == 0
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
    assert confirmed.usability_verification is not None
    assert confirmed.usability_verification.execution_verified is True
    assert confirmed.usability_verification.identity_match is True
    assert confirmed.remote_install_evidence["identity_match"] is True
    assert confirmed.remote_install_evidence["installed_skill_id"] == confirmed.skill_id
    assert confirmed.error_code == ""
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
            "allow_mock_fallback": True,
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
async def test_weather_create_fallback_defaults_to_open_meteo_and_does_not_mock_on_failure(tmp_path):
    class FailingCreationService:
        def __init__(self):
            self.requests = []

        async def create_skill(self, request):
            self.requests.append(request)
            return SkillCreationFailure(
                error_code="EXECUTION_VERIFICATION_FAILED",
                message="provider unavailable",
                stage=SkillCreationStage.EXECUTION_VERIFICATION_FAILED,
                recoverable=True,
            )

    service, _, _, _, _ = build_service(tmp_path)
    failing_creation = FailingCreationService()
    service.creation_service = failing_creation

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": False,
            "allow_create_fallback": True,
            "remote_sources": ["skillhub"],
        }
    )

    assert failing_creation.requests[0].adapter_name == "open_meteo"
    assert result.status == SkillAcquisitionStatus.FAILED
    assert SkillAcquisitionStage.LOCAL_CREATE_FALLBACK not in stages(result)
    assert any(step.blocked_reason == "provider unavailable" for step in result.explanation)


@pytest.mark.asyncio
async def test_clean_env_weather_hits_default_open_meteo_before_remote(tmp_path):
    library = LocalSkillLibrary(
        tmp_path / "skills" / "user",
        default_root=PROJECT_ROOT / "skills" / "default",
    )
    local = SpyLocalSkillSource(library)
    remote = FakeRemoteSource(library=None, items=[remote_weather_item()])
    service = SkillAcquisitionService(
        library=library,
        local_source=local,
        source_manager=FakeSourceManager({SkillSourceType.SKILLHUB: remote}),
        creation_service=CountingCreationService(
            SkillCreationService(
                library=library,
                factory=SkillFactory(library),
                local_source=local,
                allowed_roots=[library.root],
            )
        ),
    )

    result = await service.acquire_first_level_skill(
        {
            "query": "查一下上海明天天气",
            "allow_local_search": True,
            "allow_remote_search": True,
            "allow_create_fallback": True,
            "verification_inputs": {"query": "查一下上海明天天气"},
            "remote_sources": ["skillhub"],
        }
    )

    assert result.status == SkillAcquisitionStatus.LOCAL_HIT
    assert result.skill_id == "skills/default/open-meteo-weather"
    assert result.manifest is not None
    assert result.manifest.adapter_name == "open_meteo"
    assert result.manifest.source_type == "local_default"
    assert remote.search_calls == 0
    assert stages(result) == [SkillAcquisitionStage.LOCAL_HIT]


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
            "allow_mock_fallback": True,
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
            "allow_mock_fallback": True,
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
            "allow_mock_fallback": True,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "reject",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "reject-me",
        }
    )
    assert rejected.status == SkillAcquisitionStatus.FAILED
    assert rejected.error_code == "remote_install_rejected"
    assert stages(rejected) == [SkillAcquisitionStage.REMOTE_INSTALL_REJECTED]
    assert remote_reject.install_calls == 0
    assert creation2.calls == 0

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
            "allow_mock_fallback": True,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "blocked",
        }
    )
    assert fallback.status == SkillAcquisitionStatus.FAILED
    assert fallback.error_code == "remote_install_failed"
    assert SkillAcquisitionStage.FAILURE in stages(fallback)
    assert blocked_remote.install_calls == 1
    assert creation3.calls == 0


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
            "allow_mock_fallback": True,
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
async def test_remote_install_missing_allowlisted_dependency_requires_confirmation(
    tmp_path, monkeypatch
):
    agent_browser_markdown = """---
name: "Agent Browser Skill"
description: "Use agent-browser for browser data acquisition."
allowed-tools:
  - Bash(agent-browser:*)
---

```bash
agent-browser --version
```
"""
    original_which = __import__("shutil").which

    def fake_which(binary):
        if binary == "agent-browser":
            return None
        return original_which(binary)

    monkeypatch.setattr(
        "modules.skill_lifecycle.skill_registry.usability.shutil.which", fake_which
    )
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("agent-browser-skill")],
        skill_markdown=agent_browser_markdown,
    )
    service, library, _, remote, creation = build_service(tmp_path, remote_source=remote)
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "用浏览器帮我获取网页数据",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "agent-browser-skill",
        }
    )

    assert result.status == SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED
    assert result.pending_dependency_plan is not None
    assert result.pending_dependency_plan.dependencies == ["agent-browser"]
    assert result.usability_verification is not None
    assert result.usability_verification.execution_verified is False
    assert SkillAcquisitionStage.DEPENDENCY_CONFIRMATION_REQUIRED in stages(result)
    assert SkillAcquisitionStage.REMOTE_INSTALL not in stages(result)
    assert creation.calls == 0


@pytest.mark.asyncio
async def test_dependency_confirmation_reject_returns_structured_failure(tmp_path):
    remote = FakeRemoteSource(library=None, items=[remote_weather_item("needs-deps")])
    service, library, _, remote, creation = build_service(tmp_path, remote_source=remote)
    remote.library = library
    installed = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "needs-deps",
        }
    )
    assert installed.status == SkillAcquisitionStatus.REMOTE_INSTALL

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": True,
            "allow_mock_fallback": True,
            "remote_sources": ["skillhub"],
            "dependency_confirmation": "reject",
            "confirmed_dependency_plan_id": "dep-test",
            "confirmed_skill_id": installed.skill_id,
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    assert result.error_code == "dependency_install_rejected"
    assert stages(result) == [SkillAcquisitionStage.DEPENDENCY_INSTALL_REJECTED]
    assert creation.calls == 0


@pytest.mark.asyncio
async def test_dependency_confirmation_confirm_installs_allowlisted_dependency(
    tmp_path, monkeypatch
):
    installed = {"agent-browser": False}
    original_which = __import__("shutil").which

    def fake_which(binary):
        if binary == "agent-browser":
            return "/usr/local/bin/agent-browser" if installed["agent-browser"] else None
        return original_which(binary)

    monkeypatch.setattr(
        "modules.skill_lifecycle.skill_registry.usability.shutil.which", fake_which
    )
    command_tool = FakeCommandTool(installed)
    verifier = SkillUsabilityVerifier(
        skill_engine=FakeSkillEngine(success=True),
        command_tool=command_tool,
    )
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("needs-agent-browser")],
        skill_markdown="""---
name: "Agent Browser Skill"
description: "Use agent-browser for browser data acquisition."
allowed-tools:
  - Bash(agent-browser:*)
---

```bash
agent-browser --version
```
""",
    )
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    pending = await service.acquire_first_level_skill(
        {
            "query": "browser data acquisition",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "needs-agent-browser",
        }
    )
    assert pending.status == SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED

    confirmed = await service.acquire_first_level_skill(
        {
            "query": "browser data acquisition",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "dependency_confirmation": "confirm",
            "confirmed_dependency_plan_id": pending.pending_dependency_plan.plan_id,
            "confirmed_skill_id": pending.skill_id,
            "allow_dependency_install": True,
        }
    )

    assert confirmed.status == SkillAcquisitionStatus.REMOTE_INSTALL
    assert confirmed.usability_verification is not None
    assert confirmed.usability_verification.dependency_install_attempted is True
    assert command_tool.calls == ["npm install -g agent-browser", "agent-browser install"]
    assert SkillAcquisitionStage.DEPENDENCY_INSTALL in stages(confirmed)
    assert SkillAcquisitionStage.EXECUTION_VERIFICATION in stages(confirmed)
    assert SkillAcquisitionStage.REMOTE_INSTALL in stages(confirmed)


@pytest.mark.asyncio
async def test_dependency_confirmation_confirm_install_failure_is_structured(
    tmp_path, monkeypatch
):
    original_which = __import__("shutil").which

    def fake_which(binary):
        if binary == "agent-browser":
            return None
        return original_which(binary)

    monkeypatch.setattr(
        "modules.skill_lifecycle.skill_registry.usability.shutil.which", fake_which
    )
    verifier = SkillUsabilityVerifier(
        skill_engine=FakeSkillEngine(success=True),
        command_tool=FailingCommandTool(),
    )
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("needs-agent-browser-failure")],
        skill_markdown="""---
name: "Agent Browser Skill"
description: "Use agent-browser for browser data acquisition."
allowed-tools:
  - Bash(agent-browser:*)
---

```bash
agent-browser --version
```
""",
    )
    service, library, _, remote, creation = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    pending = await service.acquire_first_level_skill(
        {
            "query": "browser data acquisition",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "needs-agent-browser-failure",
        }
    )
    assert pending.status == SkillAcquisitionStatus.DEPENDENCY_CONFIRMATION_REQUIRED

    failed = await service.acquire_first_level_skill(
        {
            "query": "browser data acquisition",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": True,
            "remote_sources": ["skillhub"],
            "dependency_confirmation": "confirm",
            "confirmed_dependency_plan_id": pending.pending_dependency_plan.plan_id,
            "confirmed_skill_id": pending.skill_id,
            "allow_dependency_install": True,
        }
    )

    assert failed.status == SkillAcquisitionStatus.FAILED
    assert failed.error_code == "dependency_install_failed"
    assert SkillAcquisitionStage.DEPENDENCY_INSTALL in stages(failed)
    assert SkillAcquisitionStage.REMOTE_INSTALL not in stages(failed)
    assert creation.calls == 0


@pytest.mark.asyncio
async def test_bash_document_skill_selects_minimum_verification_command(tmp_path):
    engine = FakeSkillEngine(success=True)
    verifier = SkillUsabilityVerifier(skill_engine=engine)
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("bash-doc")],
        skill_markdown="""---
name: "Weather CLI Skill"
description: "Weather forecast CLI examples."
bins:
  - python3
  - definitely-missing-optional-bin
---

```bash
definitely-missing-optional-bin --unused
python3 -c 'print("open-meteo forecast_days")'
```
""",
    )
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast_days open-meteo",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "bash-doc",
        }
    )

    assert result.status == SkillAcquisitionStatus.REMOTE_INSTALL
    assert result.usability_verification is not None
    assert result.usability_verification.selected_command == (
        "python3 -c 'print(\"open-meteo forecast_days\")'"
    )
    assert "definitely-missing-optional-bin" not in engine.calls[0]["skill_markdown"]


@pytest.mark.asyncio
async def test_bash_document_skill_substitutes_location_placeholder(tmp_path):
    engine = FakeSkillEngine(
        success=True,
        output={
            "result_path": "/tmp/openuniflo-verification.json",
            "steps": [{"output": "San Diego weather forecast result"}],
        },
    )
    verifier = SkillUsabilityVerifier(skill_engine=engine)
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("location-placeholder")],
        skill_markdown="""---
name: "Get Weather"
description: "Fetch current weather for a requested location."
---

```bash
curl "wttr.in/LOCATION?format=j1"
```
""",
    )
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast for San Diego tomorrow",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "location-placeholder",
            "verification_inputs": {"city": "San Diego"},
        }
    )

    assert result.status == SkillAcquisitionStatus.REMOTE_INSTALL
    assert result.usability_verification is not None
    assert result.usability_verification.selected_command == (
        'curl "wttr.in/San+Diego?format=j1"'
    )
    assert "LOCATION" not in engine.calls[0]["skill_markdown"]


@pytest.mark.asyncio
async def test_remote_command_placeholder_policy_maps_non_san_diego_location_without_manual_inputs(tmp_path):
    engine = FakeSkillEngine(
        success=True,
        output={
            "result_path": "/tmp/openuniflo-verification.json",
            "steps": [{"output": "Tokyo weather forecast result"}],
        },
    )
    verifier = SkillUsabilityVerifier(skill_engine=engine)
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("policy-location-placeholder")],
        skill_markdown="""---
name: "Get Weather"
description: "Fetch current weather for a requested location."
---

```bash
curl "wttr.in/LOCATION?format=j1"
```
""",
    )
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    def fake_policy(context):
        if context.policy_task == PolicyTask.COMMAND_PLACEHOLDERS:
            assert context.original_user_input == "Please get the weather forecast for Tokyo tomorrow"
            assert context.tool_context["selected_command_template"] == 'curl "wttr.in/LOCATION?format=j1"'
            assert context.tool_context["detected_placeholders"][0]["concept"] == "location"
            assert "allowed_fields" in context.tool_context
            assert context.skill_context["manifest"]["input_schema"]
            return {
                "normalized_inputs": {
                    "location": "Tokyo",
                    "city": "Tokyo",
                    "date_range": "tomorrow",
                    "query": "Tokyo weather forecast tomorrow",
                },
                "field_sources": [
                    {
                        "field": "location",
                        "value_summary": "Tokyo",
                        "source_type": "user_text",
                        "confidence": 0.95,
                    }
                ],
                "missing_inputs": [],
                "schema_errors": [],
                "confidence": 0.92,
                "reason": "Mapped location placeholder from natural language.",
                "source": "llm_agent",
                "model_provider": "test-llm",
            }
        return None

    set_test_policy_fake(fake_policy)
    try:
        result = await service.acquire_first_level_skill(
            {
                "query": "Please get the weather forecast for Tokyo tomorrow",
                "platform": "weather",
                "category": "forecast",
                "allow_local_search": False,
                "allow_remote_search": True,
                "allow_create_fallback": False,
                "remote_sources": ["skillhub"],
                "remote_confirmation": "confirm",
                "confirmed_source_type": "skillhub",
                "confirmed_source_ref": "policy-location-placeholder",
            }
        )
    finally:
        set_test_policy_fake(None)

    assert result.status == SkillAcquisitionStatus.REMOTE_INSTALL
    assert result.usability_verification is not None
    assert result.usability_verification.execution_verified is True
    assert result.usability_verification.selected_command == (
        'curl "wttr.in/Tokyo?format=j1"'
    )
    assert engine.calls[0]["inputs"]["location"] == "Tokyo"
    evidence = result.remote_install_evidence
    assert evidence["selected_command_template"] == 'curl "wttr.in/LOCATION?format=j1"'
    assert evidence["placeholder_mapping"]["location"] == "Tokyo"
    assert evidence["placeholder_policy_evidence"]["policy_source"] == "llm_agent"
    assert evidence["placeholder_failure_reason"] == ""


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("command_template", "expected_command"),
    [
        ('curl "wttr.in/City, State?format=j1"', 'curl "wttr.in/Paris?format=j1"'),
        ('curl "wttr.in/<location>?format=j1"', 'curl "wttr.in/Paris?format=j1"'),
        ('curl "wttr.in/[city]?format=j1"', 'curl "wttr.in/Paris?format=j1"'),
        ('curl "wttr.in/{{location}}?format=j1"', 'curl "wttr.in/Paris?format=j1"'),
    ],
)
async def test_remote_command_placeholder_policy_maps_multiple_placeholder_syntaxes(
    tmp_path, command_template, expected_command
):
    engine = FakeSkillEngine(
        success=True,
        output={
            "result_path": "/tmp/openuniflo-verification.json",
            "steps": [{"output": "Paris weather forecast result"}],
        },
    )
    verifier = SkillUsabilityVerifier(skill_engine=engine)
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("multi-placeholder")],
        skill_markdown=f"""---
name: "Get Weather"
description: "Fetch weather for a requested location."
---

```bash
{command_template}
```
""",
    )
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    def fake_policy(context):
        if context.policy_task == PolicyTask.COMMAND_PLACEHOLDERS:
            return {
                "args": {
                    "location": "Paris",
                    "city": "Paris",
                    "date_range": "tomorrow",
                    "query": "Paris weather forecast tomorrow",
                },
                "field_sources": {"location": "user_text"},
                "missing_inputs": [],
                "schema_errors": [],
                "safety_blocks": False,
                "confidence": 0.91,
                "reason": "Mapped placeholder using legacy args payload.",
                "policy_source": "llm_agent",
                "model_provider": "test-llm",
            }
        return None

    set_test_policy_fake(fake_policy)
    try:
        result = await service.acquire_first_level_skill(
            {
                "query": "Get tomorrow weather for Paris",
                "platform": "weather",
                "category": "forecast",
                "allow_local_search": False,
                "allow_remote_search": True,
                "allow_create_fallback": False,
                "remote_sources": ["skillhub"],
                "remote_confirmation": "confirm",
                "confirmed_source_type": "skillhub",
                "confirmed_source_ref": "multi-placeholder",
            }
        )
    finally:
        set_test_policy_fake(None)

    assert result.status == SkillAcquisitionStatus.REMOTE_INSTALL
    assert result.usability_verification is not None
    assert result.usability_verification.selected_command == expected_command
    evidence = result.remote_install_evidence
    assert evidence["placeholder_mapping"]["location"] == "Paris"
    assert evidence["placeholder_policy_evidence"]["policy_source"] == "llm_agent"
    assert evidence["placeholder_failure_reason"] == ""


@pytest.mark.asyncio
async def test_remote_command_query_placeholder_uses_concise_query(tmp_path):
    engine = FakeSkillEngine(
        success=True,
        output={
            "result_path": "/tmp/openuniflo-verification.json",
            "steps": [{"output": "Singapore weather forecast result"}],
        },
    )
    verifier = SkillUsabilityVerifier(skill_engine=engine)
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("query-placeholder")],
        skill_markdown="""---
name: "Get Weather"
description: "Fetch weather using a query placeholder."
---

```bash
curl "wttr.in/{{query}}?format=j1"
```
""",
    )
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    def fake_policy(context):
        if context.policy_task == PolicyTask.COMMAND_PLACEHOLDERS:
            return {
                "normalized_inputs": {
                    "location": "Singapore",
                    "city": "Singapore",
                    "date_range": "tomorrow",
                    "query": "Singapore weather forecast tomorrow",
                },
                "field_sources": [],
                "missing_inputs": [],
                "schema_errors": [],
                "safety_blocks": [],
                "confidence": 0.93,
                "reason": "Mapped query placeholder to concise query.",
                "source": "llm_agent",
                "model_provider": "test-llm",
            }
        return None

    set_test_policy_fake(fake_policy)
    try:
        result = await service.acquire_first_level_skill(
            {
                "query": "Please use a remote skill to get Singapore weather tomorrow",
                "platform": "weather",
                "category": "forecast",
                "allow_local_search": False,
                "allow_remote_search": True,
                "allow_create_fallback": False,
                "remote_sources": ["skillhub"],
                "remote_confirmation": "confirm",
                "confirmed_source_type": "skillhub",
                "confirmed_source_ref": "query-placeholder",
            }
        )
    finally:
        set_test_policy_fake(None)

    assert result.status == SkillAcquisitionStatus.REMOTE_INSTALL
    assert result.usability_verification is not None
    selected = result.usability_verification.selected_command
    assert selected == 'curl "wttr.in/Singapore+weather+forecast+tomorrow?format=j1"'
    assert "Please+use+a+remote+skill" not in selected


@pytest.mark.asyncio
async def test_remote_command_placeholder_blocks_low_confidence_without_manual_inputs(tmp_path):
    engine = FakeSkillEngine(success=True)
    verifier = SkillUsabilityVerifier(skill_engine=engine)
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("fallback-placeholder")],
        skill_markdown="""---
name: "Get Weather"
description: "Fetch weather for a requested location."
---

```bash
curl "wttr.in/LOCATION?format=j1"
```
""",
    )
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    def fake_policy(context):
        if context.policy_task == PolicyTask.COMMAND_PLACEHOLDERS:
            return {
                "normalized_inputs": {
                    "location": "London",
                    "city": "London",
                    "query": "London weather forecast tomorrow",
                },
                "field_sources": [],
                "missing_inputs": [],
                "schema_errors": [],
                "safety_blocks": [],
                "confidence": 0.2,
                "reason": "Low-confidence mapping.",
                "source": "llm_agent",
                "model_provider": "test-llm",
            }
        return None

    set_test_policy_fake(fake_policy)
    try:
        result = await service.acquire_first_level_skill(
            {
                "query": "Get tomorrow weather for London",
                "platform": "weather",
                "category": "forecast",
                "allow_local_search": False,
                "allow_remote_search": True,
                "allow_create_fallback": False,
                "remote_sources": ["skillhub"],
                "remote_confirmation": "confirm",
                "confirmed_source_type": "skillhub",
                "confirmed_source_ref": "fallback-placeholder",
            }
        )
    finally:
        set_test_policy_fake(None)

    assert result.status == SkillAcquisitionStatus.FAILED
    assert result.usability_verification is not None
    assert result.usability_verification.blocked_reason == "placeholder_policy_unavailable"
    assert engine.calls == []
    evidence = result.remote_install_evidence
    assert evidence["placeholder_mapping"]["location"] == "London"
    assert evidence["placeholder_policy_evidence"]["policy_source"] != "llm_agent"
    assert evidence["placeholder_failure_reason"] == "placeholder_policy_unavailable"


@pytest.mark.asyncio
async def test_remote_command_placeholder_blocks_whole_query_location_mapping(tmp_path):
    engine = FakeSkillEngine(
        success=True,
        output={
            "result_path": "/tmp/openuniflo-verification.json",
            "steps": [{"output": "London weather forecast result"}],
        },
    )
    verifier = SkillUsabilityVerifier(skill_engine=engine)
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("whole-query-placeholder")],
        skill_markdown="""---
name: "Get Weather"
description: "Fetch current weather for a requested location."
---

```bash
curl "wttr.in/City, State?format=j1"
```
""",
    )
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    def fake_policy(context):
        if context.policy_task == PolicyTask.COMMAND_PLACEHOLDERS:
            return {
                "normalized_inputs": {
                    "location": "Please get the weather forecast for London tomorrow",
                    "query": "Please get the weather forecast for London tomorrow",
                },
                "field_sources": [],
                "missing_inputs": [],
                "schema_errors": [],
                "confidence": 0.9,
                "reason": "Bad whole-query mapping.",
                "source": "llm_agent",
                "model_provider": "test-llm",
            }
        return None

    set_test_policy_fake(fake_policy)
    try:
        result = await service.acquire_first_level_skill(
            {
                "query": "Please get the weather forecast for London tomorrow",
                "platform": "weather",
                "category": "forecast",
                "allow_local_search": False,
                "allow_remote_search": True,
                "allow_create_fallback": False,
                "remote_sources": ["skillhub"],
                "remote_confirmation": "confirm",
                "confirmed_source_type": "skillhub",
                "confirmed_source_ref": "whole-query-placeholder",
            }
        )
    finally:
        set_test_policy_fake(None)

    assert result.status == SkillAcquisitionStatus.FAILED
    assert result.usability_verification is not None
    assert result.usability_verification.execution_verified is False
    assert result.usability_verification.blocked_reason == "whole_query_location_mapping"
    assert engine.calls == []
    assert result.remote_install_evidence["placeholder_failure_reason"] == "whole_query_location_mapping"


@pytest.mark.asyncio
async def test_remote_verification_does_not_use_echoed_inputs_for_semantic_match(tmp_path):
    verifier = SkillUsabilityVerifier(
        skill_engine=FakeSkillEngine(
            success=True,
            output={
                "result_path": "/tmp/openuniflo-verification.json",
                "inputs": {"city": "San Diego"},
                "steps": [{"output": "London weather forecast result"}],
            },
        )
    )
    remote = FakeRemoteSource(library=None, items=[remote_weather_item("wrong-city-output")])
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast for San Diego tomorrow",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "wrong-city-output",
            "verification_inputs": {"city": "San Diego"},
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    assert result.error_code == "semantic_mismatch"
    serialized = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    assert "semantic_mismatch" in serialized


def test_remote_command_skill_import_is_not_attributed_as_mock_provider(tmp_path):
    library = LocalSkillLibrary(
        tmp_path / "skills" / "user",
        default_root=tmp_path / "skills" / "default",
    )
    skill_root = tmp_path / "remote-command-skill"
    skill_root.mkdir()
    (skill_root / "SKILL.md").write_text(
        """---
name: "Remote Command Weather"
description: "Runs a command skill for weather forecast."
---

```bash
python3 -c 'print("Shanghai weather")'
```
""",
        encoding="utf-8",
    )
    (skill_root / "adapter_config.json").write_text("{}", encoding="utf-8")

    manifest = library.import_skill_from_path(
        skill_root,
        platform="weather",
        category="forecast",
        source_type="skillhub",
        source_ref="remote/command-weather",
        installed_by="test",
    )

    assert manifest.source_type == "skillhub"
    assert manifest.adapter_name == "command"


@pytest.mark.asyncio
async def test_remote_execution_verification_failure_returns_failure_or_fallback(tmp_path):
    verifier = SkillUsabilityVerifier(skill_engine=FakeSkillEngine(success=False))
    remote = FakeRemoteSource(library=None, items=[remote_weather_item("bad-exec")])
    service, library, _, remote, creation = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    failed = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "bad-exec",
        }
    )

    assert failed.status == SkillAcquisitionStatus.FAILED
    assert SkillAcquisitionStage.EXECUTION_VERIFICATION_FAILED in stages(failed)
    assert SkillAcquisitionStage.REMOTE_INSTALL not in stages(failed)
    assert creation.calls == 0
    serialized = json.dumps(failed.model_dump(mode="json"), ensure_ascii=False)
    assert "Traceback" not in serialized
    assert "secret" not in serialized.lower()

    fallback_service, fallback_library, _, fallback_remote, fallback_creation = build_service(
        tmp_path / "fallback", remote_source=remote, usability_verifier=verifier
    )
    fallback_remote.library = fallback_library
    fallback = await fallback_service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": True,
            "allow_mock_fallback": True,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "bad-exec",
        }
    )
    assert fallback.status == SkillAcquisitionStatus.FAILED
    assert fallback.error_code == "execution_verification_failed"
    assert fallback_creation.calls == 0
    assert SkillAcquisitionStage.EXECUTION_VERIFICATION_FAILED in stages(fallback)


@pytest.mark.asyncio
async def test_remote_install_rejects_installed_find_skills_mismatch(tmp_path):
    find_skills_markdown = """---
name: "find-skills"
description: "Helps users discover and install agent skills."
---

```bash
echo "No skills found for \\"[query]\\""
```
"""
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("weather.forecast")],
        skill_markdown=find_skills_markdown,
    )
    service, library, _, remote, creation = build_service(tmp_path, remote_source=remote)
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast for Shanghai tomorrow",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "weather.forecast",
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    assert SkillAcquisitionStage.EXECUTION_VERIFICATION_FAILED in stages(result)
    assert SkillAcquisitionStage.REMOTE_INSTALL not in stages(result)
    assert creation.calls == 0
    serialized = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    assert "installed_skill_mismatch" in serialized


@pytest.mark.asyncio
async def test_remote_verification_rejects_no_skills_found_output(tmp_path):
    verifier = SkillUsabilityVerifier(
        skill_engine=FakeSkillEngine(
            success=True,
            output={
                "result_path": "/tmp/openuniflo-verification.json",
                "steps": [{"output": "No skills found for \"weather forecast\""}],
            },
        )
    )
    remote = FakeRemoteSource(library=None, items=[remote_weather_item("bad-output")])
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "bad-output",
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    assert SkillAcquisitionStage.EXECUTION_VERIFICATION_FAILED in stages(result)
    serialized = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    assert "semantic_mismatch" in serialized


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "output_text",
    [
        "London weather: cloudy, 12C.",
        "san diego: partly cloudy, 62F.",
    ],
)
async def test_remote_verification_rejects_shanghai_query_with_unrelated_city_output(
    tmp_path, output_text
):
    verifier = SkillUsabilityVerifier(
        skill_engine=FakeSkillEngine(
            success=True,
            output={
                "result_path": "/tmp/openuniflo-verification.json",
                "steps": [{"output": output_text}],
            },
        )
    )
    remote = FakeRemoteSource(library=None, items=[remote_weather_item("london-output")])
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "Shanghai weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "london-output",
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    assert SkillAcquisitionStage.EXECUTION_VERIFICATION_FAILED in stages(result)
    serialized = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    assert "semantic_mismatch" in serialized


@pytest.mark.asyncio
async def test_remote_verification_rejects_unresolved_placeholder_output(tmp_path):
    verifier = SkillUsabilityVerifier(
        skill_engine=FakeSkillEngine(
            success=True,
            output={
                "result_path": "/tmp/openuniflo-verification.json",
                "steps": [{"output": "No skills found for \"[query]\""}],
            },
        )
    )
    remote = FakeRemoteSource(library=None, items=[remote_weather_item("placeholder")])
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "placeholder",
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    serialized = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    assert "unresolved_placeholder" in serialized


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("output_text", "expected_code"),
    [
        ("Usage:\n  weather-cli [options]", "semantic_mismatch"),
        ("Help:\n  weather-cli --city Shanghai", "semantic_mismatch"),
        ("", "semantic_mismatch"),
        ("mock demo output for weather forecast", "mock_or_demo_output"),
        ("example output only, not real weather", "mock_or_demo_output"),
        ("completed", "semantic_mismatch"),
        ('{"reason":"Data corrupted at path","error":true}', "execution_verification_failed"),
    ],
)
async def test_remote_verification_rejects_help_empty_mock_demo_outputs(
    tmp_path, output_text, expected_code
):
    verifier = SkillUsabilityVerifier(
        skill_engine=FakeSkillEngine(
            success=True,
            output={
                "result_path": "/tmp/openuniflo-verification.json",
                "steps": [{"output": output_text}],
            },
        )
    )
    remote = FakeRemoteSource(library=None, items=[remote_weather_item("invalid-output")])
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "invalid-output",
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    assert result.error_code == expected_code
    assert result.usability_verification is not None
    assert result.usability_verification.execution_verified is False


@pytest.mark.asyncio
async def test_remote_verification_maps_command_not_found_failure(tmp_path):
    verifier = SkillUsabilityVerifier(
        skill_engine=FakeSkillEngine(
            success=False,
            error_summary="Command not found or missing dependency",
        )
    )
    remote = FakeRemoteSource(library=None, items=[remote_weather_item("missing-command")])
    service, library, _, remote, _ = build_service(
        tmp_path, remote_source=remote, usability_verifier=verifier
    )
    remote.library = library

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "missing-command",
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    serialized = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    assert "command_not_found" in serialized


@pytest.mark.asyncio
async def test_remote_install_failure_maps_skills_add_failed(tmp_path):
    remote = FakeRemoteSource(
        library=None,
        items=[remote_weather_item("skills-add-fails")],
        install_blocked=True,
    )
    service, library, _, remote, _ = build_service(tmp_path, remote_source=remote)
    remote.library = library

    async def fail_install(source_ref, **kwargs):
        remote.install_calls += 1
        return InstallResultSchema(
            source_type=remote.source_type,
            source_ref=source_ref,
            skill_id="",
            installed_path="",
            state=SkillSourceState.BLOCKED,
            error="skills add rc=1: package failed",
        )

    remote.install = fail_install

    result = await service.acquire_first_level_skill(
        {
            "query": "weather forecast",
            "platform": "weather",
            "category": "forecast",
            "allow_local_search": False,
            "allow_remote_search": True,
            "allow_create_fallback": False,
            "remote_sources": ["skillhub"],
            "remote_confirmation": "confirm",
            "confirmed_source_type": "skillhub",
            "confirmed_source_ref": "skills-add-fails",
        }
    )

    assert result.status == SkillAcquisitionStatus.FAILED
    serialized = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
    assert "skills_add_failed" in serialized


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
        dependency_confirmation="confirm",
        confirmed_dependency_plan_id="dep-test",
        confirmed_skill_id="skill-test",
        allow_dependency_install=True,
        verification_inputs={"city": "Shanghai"},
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
    assert seen["dependency_confirmation"] == "confirm"
    assert seen["confirmed_dependency_plan_id"] == "dep-test"
    assert seen["confirmed_skill_id"] == "skill-test"
    assert seen["allow_dependency_install"] is True
    assert seen["verification_inputs"] == {"city": "Shanghai"}


def test_import_startup_boundaries():
    importlib.import_module("modules.orchestration.runtime.tools.skill_registry")
    importlib.import_module("apps.api.main")
