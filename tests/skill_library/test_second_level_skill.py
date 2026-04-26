import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules.audit_trace.store.run_store import RunStore
from modules.skill_lifecycle.skill_registry.factory import SkillFactory
from modules.skill_lifecycle.skill_registry.registry import LocalSkillLibrary
from modules.skill_lifecycle.skill_registry.second_level_service import SecondLevelSkillService
from modules.skill_lifecycle.skill_registry.sources.local import LocalSkillSource
from modules.orchestration.runtime.tools.skill_registry import (
    SecondLevelSkillAssembleTool,
    SecondLevelSkillExecuteTool,
)
from shared.schemas.second_level_skill import (
    SecondLevelFailureStage,
    SecondLevelSkillAssemblyResult,
    SecondLevelSkillDefinition,
    SecondLevelSkillExecutionResult,
    SecondLevelSkillFailure,
)
from shared.schemas.skill_acquisition import (
    SkillAcquisitionExplanationStep,
    SkillAcquisitionResult,
    SkillAcquisitionStage,
    SkillAcquisitionStatus,
)
from shared.schemas.skill_source import (
    EligibilityCheckSchema,
    SkillSourceState,
    SkillSourceType,
)


class FakeSkillEngine:
    def __init__(self, *, success=True):
        self.success = success
        self.calls = []

    async def execute(self, **kwargs):
        self.calls.append(kwargs)
        payload = {
            "run_id": "skill_run_1",
            "result_path": "skill_runs/skill_run_1/report.json",
            "success": self.success,
            "summary": "Finished 1 step(s), success=True",
            "steps": [
                {
                    "step_id": "fetch",
                    "tool": "data_ingest_fetch",
                    "status": "success",
                    "output": json.dumps({"schema_version": "DataResult@v1", "total": 1}),
                }
            ],
        }
        return SimpleNamespace(
            success=self.success,
            output=json.dumps(payload),
            status="completed" if self.success else "failed",
            error_summary="" if self.success else "bounded execution failure",
            error="" if self.success else "safe failure",
        )


class NonRunnableLocalSource(LocalSkillSource):
    async def check_eligibility(self, source_ref: str, **kwargs):
        return EligibilityCheckSchema(
            source_type=SkillSourceType.LOCAL,
            source_ref=source_ref,
            is_runnable=False,
            state=SkillSourceState.BLOCKED,
            errors=["not runnable"],
        )


def build_service(tmp_path, *, local_source=None, skill_engine=None):
    library = LocalSkillLibrary(
        tmp_path / "skills" / "user",
        default_root=tmp_path / "skills" / "default",
    )
    store = RunStore(tmp_path / "openuniflo.db")
    service = SecondLevelSkillService(
        library=library,
        local_source=local_source or LocalSkillSource(library),
        skill_engine=skill_engine or FakeSkillEngine(),
        store=store,
        root=tmp_path / "skills" / "second_level",
    )
    return service, library, store


def create_weather_skill(library):
    bundle = SkillFactory(library).build_skill_bundle(
        platform="weather",
        category="forecast",
        description="Local reusable weather forecast skill",
        name="Local Weather Forecast",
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
        source_ref="test_weather",
        installed_by="test",
        allow_overwrite=False,
    )


def create_named_skill(library, *, platform, category, name, source_ref):
    bundle = SkillFactory(library).build_skill_bundle(
        platform=platform,
        category=category,
        description=f"Runnable {name}",
        name=name,
        capabilities={
            "domains": [platform],
            "resources": [category],
            "intents": ["search"],
            "executable_modes": ["single_skill_run"],
        },
    )
    return library.register_bundle(
        bundle,
        source_type="local_factory",
        source_ref=source_ref,
        installed_by="test",
        allow_overwrite=False,
    )


def assembly_payload(skill_id):
    return {
        "name": "天气查询二级 skill",
        "description": "Execute one weather first-level skill through a second-level object.",
        "user_goal": "查询指定城市未来几天天气",
        "intent": "weather_forecast",
        "first_level_skill_ids": [skill_id],
        "input_contract": {"required": ["query"]},
        "output_contract": {"schema": "DataResult@v1"},
        "created_by": "pytest",
        "source_run_id": "run_source_1",
    }


@pytest.mark.asyncio
async def test_second_level_schema_supports_single_first_level_ref(tmp_path):
    service, library, _ = build_service(tmp_path)
    manifest = create_weather_skill(library)

    result = await service.assemble(assembly_payload(manifest.skill_id))

    assert isinstance(result, SecondLevelSkillAssemblyResult)
    definition = result.definition
    assert isinstance(definition, SecondLevelSkillDefinition)
    assert definition.second_level_skill_id.startswith("sls_")
    assert definition.first_level_skill_refs[0].skill_id == manifest.skill_id
    assert definition.execution_policy.mode == "single_first_level_skill"
    assert Path(result.definition_path).exists()
    loaded = service.load(definition.second_level_skill_id)
    assert loaded.second_level_skill_id == definition.second_level_skill_id


@pytest.mark.asyncio
async def test_explicit_sequential_three_skill_definition_and_execution(tmp_path):
    engine = FakeSkillEngine()
    service, library, store = build_service(tmp_path, skill_engine=engine)
    first = create_named_skill(
        library,
        platform="meituan",
        category="food",
        name="Local Life Skill",
        source_ref="local_default",
    )
    second = create_named_skill(
        library,
        platform="xiaohongshu",
        category="content",
        name="Remote Installed Skill",
        source_ref="remote_install",
    )
    third = create_named_skill(
        library,
        platform="weather",
        category="forecast",
        name="Created Weather Skill",
        source_ref="direct_create",
    )

    assembled = await service.assemble(
        {
            "name": "三来源上海周末决策二级 skill",
            "description": "Run three explicit first-level skills in declaration order.",
            "user_goal": "帮我做一个周末上海本地出行决策",
            "intent": "local_weekend_decision",
            "first_level_skill_ids": [first.skill_id, second.skill_id, third.skill_id],
            "execution_policy": {
                "mode": "explicit_sequential_first_level_skills",
                "expected_first_level_skill_count": 3,
                "allow_auto_orchestration": False,
                "allow_multi_skill_pipeline": False,
            },
            "created_by": "pytest",
        }
    )

    assert isinstance(assembled, SecondLevelSkillAssemblyResult)
    assert len(assembled.definition.first_level_skill_refs) == 3
    assert len(assembled.first_level_manifests) == 3
    assert assembled.definition.execution_policy.mode == "explicit_sequential_first_level_skills"

    result = await service.execute(
        {
            "second_level_skill_id": assembled.definition.second_level_skill_id,
            "inputs": {"query": "上海周末本地出行决策"},
            "user_id": "pytest",
        }
    )

    assert isinstance(result, SecondLevelSkillExecutionResult)
    assert result.first_level_skill_ids == [first.skill_id, second.skill_id, third.skill_id]
    assert [call["skill_id"] for call in engine.calls] == [
        first.skill_id,
        second.skill_id,
        third.skill_id,
    ]
    assert [item["order"] for item in result.output_summary["first_level_results"]] == [1, 2, 3]

    run = store.get_run(result.run_id)
    assert run.shared_context.used_skills == [first.skill_id, second.skill_id, third.skill_id]
    relations = store.list_audit_relation_refs(result.run_id)
    used_first_level = [
        r.to_id
        for r in relations
        if r.from_type == "second_level_skill"
        and r.to_type == "first_level_skill"
        and r.relation_type.value == "uses_skill"
    ]
    assert used_first_level == [first.skill_id, second.skill_id, third.skill_id]


@pytest.mark.asyncio
async def test_assembly_from_successful_acquisition_result(tmp_path):
    service, library, _ = build_service(tmp_path)
    manifest = create_weather_skill(library)
    acquisition = SkillAcquisitionResult(
        status=SkillAcquisitionStatus.LOCAL_HIT,
        skill_id=manifest.skill_id,
        manifest=manifest,
        source_type=SkillSourceType.LOCAL,
        source_ref=manifest.skill_id,
        explanation=[
            SkillAcquisitionExplanationStep(
                stage=SkillAcquisitionStage.LOCAL_HIT,
                reason="local hit",
                source_type=SkillSourceType.LOCAL,
                source_ref=manifest.skill_id,
            )
        ],
    )

    result = await service.assemble(
        {
            "name": "Acquired Weather Second Level",
            "description": "Assembled from acquisition result.",
            "user_goal": "weather goal",
            "first_level_skill_ids": [manifest.skill_id],
            "acquisition_result": acquisition.model_dump(mode="json"),
            "created_by": "pytest",
        }
    )

    assert isinstance(result, SecondLevelSkillAssemblyResult)
    assert result.definition.first_level_skill_refs[0].skill_id == manifest.skill_id
    assert result.definition.source_refs.source_acquisition_status == "local_hit"
    assert result.definition.source_refs.source_acquisition_ref == manifest.skill_id
    assert result.definition.source_refs.source_acquisition_refs == [
        {"status": "local_hit", "ref": manifest.skill_id}
    ]


@pytest.mark.asyncio
async def test_execute_second_level_calls_first_level_and_records_audit(tmp_path):
    engine = FakeSkillEngine()
    service, library, store = build_service(tmp_path, skill_engine=engine)
    manifest = create_weather_skill(library)
    assembled = await service.assemble(assembly_payload(manifest.skill_id))

    result = await service.execute(
        {
            "second_level_skill_id": assembled.definition.second_level_skill_id,
            "inputs": {"query": "Shanghai weather forecast"},
            "user_id": "pytest",
        }
    )

    assert isinstance(result, SecondLevelSkillExecutionResult)
    assert result.status == "completed"
    assert result.first_level_skill_id == manifest.skill_id
    assert engine.calls[0]["skill_id"] == manifest.skill_id
    assert engine.calls[0]["inputs"]["query"] == "Shanghai weather forecast"

    run = store.get_run(result.run_id)
    assert run.second_level_skill_id == assembled.definition.second_level_skill_id
    assert run.status.value == "completed"

    artifacts = store.list_artifact_refs(result.run_id)
    relations = store.list_audit_relation_refs(result.run_id)
    assert len(artifacts) == 1
    assert artifacts[0].artifact_type.value == "result"
    relation_pairs = {(r.from_type, r.to_type, r.relation_type.value) for r in relations}
    assert ("run", "second_level_skill", "uses_skill") in relation_pairs
    assert ("second_level_skill", "first_level_skill", "uses_skill") in relation_pairs
    assert ("run", "artifact", "produced_artifact") in relation_pairs
    assert ("second_level_skill", "source_run", "created_by") in relation_pairs


@pytest.mark.asyncio
async def test_failure_paths_are_bounded(tmp_path):
    service, library, _ = build_service(tmp_path)
    manifest = create_weather_skill(library)

    missing = await service.assemble(assembly_payload("missing_skill"))
    assert isinstance(missing, SecondLevelSkillFailure)
    assert missing.stage == SecondLevelFailureStage.FIRST_LEVEL_VALIDATION_FAILED
    assert "\n" not in missing.details["reason"]

    multi = await service.assemble(
        {**assembly_payload(manifest.skill_id), "first_level_skill_ids": [manifest.skill_id, "other"]}
    )
    assert isinstance(multi, SecondLevelSkillFailure)
    assert multi.stage == SecondLevelFailureStage.CONTRACT_VALIDATION_FAILED

    assembled = await service.assemble(assembly_payload(manifest.skill_id))
    bad_input = await service.execute(
        {
            "second_level_skill_id": assembled.definition.second_level_skill_id,
            "inputs": {},
        }
    )
    assert isinstance(bad_input, SecondLevelSkillFailure)
    assert bad_input.stage == SecondLevelFailureStage.INPUT_VALIDATION_FAILED
    assert bad_input.details["missing_inputs"] == ["query"]

    failed_engine_service, failed_library, _ = build_service(
        tmp_path / "failed", skill_engine=FakeSkillEngine(success=False)
    )
    failed_manifest = create_weather_skill(failed_library)
    failed_assembled = await failed_engine_service.assemble(
        assembly_payload(failed_manifest.skill_id)
    )
    failed = await failed_engine_service.execute(
        {
            "second_level_skill_id": failed_assembled.definition.second_level_skill_id,
            "inputs": {"query": "Shanghai weather"},
        }
    )
    assert isinstance(failed, SecondLevelSkillFailure)
    assert failed.stage == SecondLevelFailureStage.EXECUTION_FAILED
    assert failed.run_id
    assert "traceback" not in json.dumps(failed.model_dump(mode="json")).lower()


@pytest.mark.asyncio
async def test_non_runnable_first_level_skill_is_rejected(tmp_path):
    library = LocalSkillLibrary(
        tmp_path / "skills" / "user",
        default_root=tmp_path / "skills" / "default",
    )
    manifest = create_weather_skill(library)
    service = SecondLevelSkillService(
        library=library,
        local_source=NonRunnableLocalSource(library),
        skill_engine=FakeSkillEngine(),
        store=RunStore(tmp_path / "openuniflo.db"),
        root=tmp_path / "skills" / "second_level",
    )

    result = await service.assemble(assembly_payload(manifest.skill_id))

    assert isinstance(result, SecondLevelSkillFailure)
    assert result.error_code == "FIRST_LEVEL_SKILL_NOT_RUNNABLE"


@pytest.mark.asyncio
async def test_runtime_tools_and_boundary_no_retrieval_or_orchestration(tmp_path, monkeypatch):
    service, library, _ = build_service(tmp_path)
    manifest = create_weather_skill(library)

    async def fake_assemble(request):
        return await service.assemble(request)

    async def fake_execute(request):
        return await service.execute(request)

    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.skill_registry.assemble_second_level_skill",
        fake_assemble,
    )
    monkeypatch.setattr(
        "modules.orchestration.runtime.tools.skill_registry.execute_second_level_skill",
        fake_execute,
    )

    assemble_tool = SecondLevelSkillAssembleTool()
    assembled = await assemble_tool.execute(
        name="Tool Weather",
        description="Tool assembled second-level skill",
        user_goal="weather",
        first_level_skill_ids=[manifest.skill_id],
    )
    assert assembled.success is True
    assembled_payload = json.loads(assembled.output)
    second_level_skill_id = assembled_payload["definition"]["second_level_skill_id"]

    execute_tool = SecondLevelSkillExecuteTool()
    executed = await execute_tool.execute(
        second_level_skill_id=second_level_skill_id,
        inputs={"query": "Shanghai weather"},
    )
    assert executed.success is True
    assert json.loads(executed.output)["status"] == "completed"

    rejected = await service.assemble(
        {**assembly_payload(manifest.skill_id), "first_level_skill_ids": [manifest.skill_id, "auto_other"]}
    )
    assert isinstance(rejected, SecondLevelSkillFailure)
    assert rejected.error_code == "INVALID_ASSEMBLY_REQUEST"
