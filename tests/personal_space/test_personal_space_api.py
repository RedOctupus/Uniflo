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
from shared.schemas.second_level_skill import SecondLevelSkillExecutionResult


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

