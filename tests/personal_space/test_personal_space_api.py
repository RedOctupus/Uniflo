from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from modules.orchestration.api import api
from modules.orchestration.api.api import app
from modules.orchestration.runtime.tools import skill_registry
from modules.orchestration.runtime.tools.skill_registry import (
    PersonalSpaceSecondLevelSkillExecuteTool,
)
from shared.schemas.personal_space import (
    PersonalAssetExecutionResult,
    PersonalAssetFailure,
    PersonalAssetFailureStage,
    PersonalAssetListResult,
    PersonalAssetResult,
    PersonalAssetStatus,
    PersonalSpaceSecondLevelSkillAsset,
)
from shared.schemas.natural_language_routing import (
    NaturalLanguageNextAction,
    NaturalLanguageRouteResult,
    NaturalLanguageRouteStatus,
    NaturalLanguageRouteType,
)
from shared.schemas.second_level_skill import SecondLevelSkillExecutionResult
from shared.schemas.second_level_auto_composition import (
    SecondLevelAutoCompositionResult,
    SecondLevelAutoCompositionStatus,
    SecondLevelCompositionPlan,
)
from shared.schemas.second_level_skill import (
    SecondLevelExecutionPolicy,
    SecondLevelExecutionPolicyMode,
    SecondLevelFirstLevelSkillRef,
    SecondLevelSkillDefinition,
)
from shared.schemas.skill_acquisition import SkillAcquisitionResult, SkillAcquisitionStatus
from shared.schemas.skill_manifest import SkillManifest


client = TestClient(app)


def make_asset() -> PersonalSpaceSecondLevelSkillAsset:
    return PersonalSpaceSecondLevelSkillAsset(
        asset_id="psa_api",
        user_id="user_api",
        display_name="API Asset",
        description="API description",
        tags=["api"],
        status=PersonalAssetStatus.ACTIVE,
        source_second_level_skill_id="sls_api",
        source_run_id="run_source",
        assembly_run_id="run_assembly",
    )


def make_auto_compose_result() -> SecondLevelAutoCompositionResult:
    manifest = SkillManifest(
        skill_id="weather_forecast",
        name="Weather Forecast",
        platform="weather",
        category="forecast",
        created_at="2026-04-24T00:00:00Z",
        updated_at="2026-04-24T00:00:00Z",
    )
    policy = SecondLevelExecutionPolicy(
        mode=SecondLevelExecutionPolicyMode.SINGLE_FIRST_LEVEL_SKILL,
        expected_first_level_skill_count=1,
    )
    definition = SecondLevelSkillDefinition(
        second_level_skill_id="sls_auto_api",
        name="Auto API Skill",
        description="Auto API description",
        user_goal="weather",
        first_level_skill_refs=[
            SecondLevelFirstLevelSkillRef(
                skill_id=manifest.skill_id,
                name=manifest.name,
                platform=manifest.platform,
                category=manifest.category,
            )
        ],
        execution_policy=policy,
    )
    return SecondLevelAutoCompositionResult(
        status=SecondLevelAutoCompositionStatus.COMPLETED,
        plan=SecondLevelCompositionPlan(
            name="Auto API Skill",
            description="Auto API description",
            user_goal="weather",
            first_level_needs=[{"query": "weather", "platform": "weather", "category": "forecast"}],
            execution_policy=policy,
        ),
        acquisition_results=[
            SkillAcquisitionResult(
                status=SkillAcquisitionStatus.LOCAL_HIT,
                skill_id=manifest.skill_id,
                manifest=manifest,
            )
        ],
        definition=definition,
        validation=SecondLevelSkillExecutionResult(
            second_level_skill_id="sls_auto_api",
            run_id="run_auto_api",
        ),
        save_decision={
            "status": "saved",
            "should_save": True,
            "asset_id": "psa_api",
            "reason": "saved",
        },
        personal_asset=make_asset(),
    )


def test_personal_space_api_save_list_detail_update_disable_delete(monkeypatch):
    asset = make_asset()
    calls = []

    monkeypatch.setattr(
        api.personal_space_api,
        "save_second_level_skill_asset",
        lambda request: calls.append(("save", request)) or PersonalAssetResult(asset=asset),
    )
    monkeypatch.setattr(
        api.personal_space_api,
        "list_second_level_skill_assets",
        lambda user_id: PersonalAssetListResult(items=[asset]),
    )
    monkeypatch.setattr(
        api.personal_space_api,
        "get_second_level_skill_asset",
        lambda asset_id, user_id: PersonalAssetResult(asset=asset),
    )
    monkeypatch.setattr(
        api.personal_space_api,
        "update_second_level_skill_asset",
        lambda asset_id, user_id, request: calls.append(("update", request))
        or PersonalAssetResult(asset=asset.model_copy(update={"display_name": "Updated"})),
    )
    monkeypatch.setattr(
        api.personal_space_api,
        "disable_second_level_skill_asset",
        lambda asset_id, user_id: PersonalAssetResult(
            asset=asset.model_copy(update={"status": PersonalAssetStatus.DISABLED})
        ),
    )
    monkeypatch.setattr(
        api.personal_space_api,
        "delete_second_level_skill_asset",
        lambda asset_id, user_id: PersonalAssetResult(asset=asset),
    )

    save = client.post(
        "/personal-space/second-level-skills",
        json={
            "user_id": "user_api",
            "source_second_level_skill_id": "sls_api",
            "display_name": "API Asset",
            "description": "API description",
            "tags": ["api"],
        },
    )
    assert save.status_code == 200
    assert save.json()["asset"]["source_second_level_skill_id"] == "sls_api"

    listed = client.get("/personal-space/second-level-skills/user_api")
    assert listed.status_code == 200
    assert listed.json()["items"][0]["asset_id"] == "psa_api"

    detail = client.get("/personal-space/second-level-skills/user_api/psa_api")
    assert detail.status_code == 200
    assert detail.json()["asset"]["assembly_run_id"] == "run_assembly"

    updated = client.put(
        "/personal-space/second-level-skills/user_api/psa_api",
        json={"display_name": "Updated"},
    )
    assert updated.status_code == 200
    assert updated.json()["asset"]["display_name"] == "Updated"

    disabled = client.post("/personal-space/second-level-skills/user_api/psa_api/disable")
    assert disabled.status_code == 200
    assert disabled.json()["asset"]["status"] == "disabled"

    deleted = client.delete("/personal-space/second-level-skills/user_api/psa_api")
    assert deleted.status_code == 200
    assert deleted.json()["asset"]["asset_id"] == "psa_api"
    assert calls[0][0] == "save"


@pytest.mark.asyncio
async def test_personal_space_execute_tool_delegates(monkeypatch):
    asset = make_asset()

    async def fake_execute(request):
        return PersonalAssetExecutionResult(
            asset=asset,
            execution=SecondLevelSkillExecutionResult(
                second_level_skill_id="sls_api",
                run_id="run_tool",
                first_level_skill_id="weather",
                first_level_skill_ids=["weather"],
            ),
        )

    monkeypatch.setattr(skill_registry, "execute_second_level_skill_asset", fake_execute)

    result = await PersonalSpaceSecondLevelSkillExecuteTool().execute(
        asset_id="psa_api",
        user_id="user_api",
        inputs={"query": "Shanghai weather"},
    )

    assert result.success is True
    payload = json.loads(result.output)
    assert payload["asset"]["source_second_level_skill_id"] == "sls_api"
    assert payload["execution"]["run_id"] == "run_tool"


def test_personal_space_api_failure_maps_to_http_error(monkeypatch):
    monkeypatch.setattr(
        api.personal_space_api,
        "get_second_level_skill_asset",
        lambda asset_id, user_id: PersonalAssetFailure(
            stage=PersonalAssetFailureStage.ASSET_NOT_FOUND,
            error_code="PERSONAL_ASSET_NOT_FOUND",
            message="missing",
            recoverable=True,
        ),
    )

    response = client.get("/personal-space/second-level-skills/user_api/missing")

    assert response.status_code == 404
    assert response.json()["detail"]["error_code"] == "PERSONAL_ASSET_NOT_FOUND"


def test_auto_compose_api_delegates_to_skill_lifecycle(monkeypatch):
    calls = []

    async def fake_auto_compose(request):
        calls.append(request)
        return make_auto_compose_result()

    monkeypatch.setattr(
        api.skill_lifecycle_api,
        "auto_compose_second_level_skill",
        fake_auto_compose,
    )

    response = client.post(
        "/second-level-skills/auto-compose",
        json={
            "user_need": "Create a reusable weather skill",
            "user_id": "user_api",
            "validation_inputs": {"query": "Shanghai weather"},
            "auto_save": True,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    assert payload["definition"]["second_level_skill_id"] == "sls_auto_api"
    assert calls[0].user_need == "Create a reusable weather skill"


def test_natural_language_route_api_delegates_to_skill_lifecycle(monkeypatch):
    calls = []

    async def fake_route(request):
        calls.append(request)
        return NaturalLanguageRouteResult(
            status=NaturalLanguageRouteStatus.ROUTED,
            route_type=NaturalLanguageRouteType.CHAT_ONLY,
            next_action=NaturalLanguageNextAction.CHAT_ONLY,
            classification_reason="chat only",
        )

    monkeypatch.setattr(
        api.skill_lifecycle_api,
        "route_natural_language_interaction",
        fake_route,
    )

    response = client.post(
        "/api/interaction/route",
        json={"user_input": "你好", "user_id": "user_api"},
    )

    assert response.status_code == 200
    assert response.json()["route_type"] == "chat_only"
    assert calls[0].user_input == "你好"
