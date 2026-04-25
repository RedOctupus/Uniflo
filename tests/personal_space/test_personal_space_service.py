from __future__ import annotations

import pytest

from modules.personal_space.service import PersonalSpaceService
from modules.personal_space.store import PersonalSpaceStore
from shared.schemas.personal_space import (
    PersonalAssetDetailResult,
    PersonalAssetExecutionResult,
    PersonalAssetFailure,
    PersonalAssetFailureStage,
    PersonalAssetListResult,
    PersonalAssetResult,
    PersonalAssetStatus,
)
from shared.schemas.second_level_skill import (
    SecondLevelFirstLevelSkillRef,
    SecondLevelSkillDefinition,
    SecondLevelSkillExecutionResult,
    SecondLevelSkillStatus,
)


def make_definition(
    second_level_skill_id: str = "sls_valid",
    *,
    status: SecondLevelSkillStatus = SecondLevelSkillStatus.ACTIVE,
) -> SecondLevelSkillDefinition:
    return SecondLevelSkillDefinition(
        second_level_skill_id=second_level_skill_id,
        name="Reusable Weather",
        description="Reusable second-level skill",
        user_goal="weather",
        first_level_skill_refs=[
            SecondLevelFirstLevelSkillRef(skill_id="weather_forecast", name="Weather")
        ],
        status=status,
    )


class FakeLifecycle:
    def __init__(self):
        self.definitions = {"sls_valid": make_definition()}
        self.execute_calls = []

    def load(self, second_level_skill_id: str) -> SecondLevelSkillDefinition:
        if second_level_skill_id not in self.definitions:
            raise KeyError(second_level_skill_id)
        return self.definitions[second_level_skill_id]

    async def execute(self, request: dict):
        self.execute_calls.append(request)
        return SecondLevelSkillExecutionResult(
            second_level_skill_id=request["second_level_skill_id"],
            run_id="run_personal_space_execution",
            first_level_skill_id="weather_forecast",
            first_level_skill_ids=["weather_forecast"],
            output_summary={"success": True, "query": request["inputs"].get("query")},
        )


def build_service(tmp_path, lifecycle: FakeLifecycle | None = None) -> PersonalSpaceService:
    lifecycle = lifecycle or FakeLifecycle()
    return PersonalSpaceService(
        store=PersonalSpaceStore(tmp_path / "personal_space.db"),
        load_second_level_skill=lifecycle.load,
        execute_second_level_skill=lifecycle.execute,
    )


def save_asset(service: PersonalSpaceService):
    result = service.save_second_level_skill_asset(
        {
            "user_id": "user_a",
            "source_second_level_skill_id": "sls_valid",
            "display_name": "My Weather Skill",
            "description": "Reusable weather helper",
            "tags": ["weather", "daily"],
            "source_run_id": "run_source",
            "assembly_run_id": "run_assembly",
            "default_inputs": {"query": "上海亲子两日游", "trip_dates": "下周末"},
            "last_successful_inputs": {
                "query": "上海亲子两日游",
                "city": "上海",
                "trip_dates": "下周末",
            },
        }
    )
    assert isinstance(result, PersonalAssetResult)
    return result.asset


def test_save_success_and_bad_second_level_id_fails_without_persistence(tmp_path):
    service = build_service(tmp_path)

    asset = save_asset(service)

    assert asset.asset_id.startswith("psa_")
    assert asset.user_id == "user_a"
    assert asset.source_second_level_skill_id == "sls_valid"
    assert asset.source_run_id == "run_source"
    assert asset.assembly_run_id == "run_assembly"
    assert asset.status == PersonalAssetStatus.ACTIVE
    assert asset.default_inputs["trip_dates"] == "下周末"
    assert asset.last_successful_inputs["city"] == "上海"

    bad = service.save_second_level_skill_asset(
        {
            "user_id": "user_a",
            "source_second_level_skill_id": "missing_sls",
            "display_name": "Broken",
        }
    )

    assert isinstance(bad, PersonalAssetFailure)
    assert bad.stage == PersonalAssetFailureStage.SECOND_LEVEL_VALIDATION_FAILED
    listed = service.list_second_level_skill_assets("user_a")
    assert isinstance(listed, PersonalAssetListResult)
    assert [item.asset_id for item in listed.items] == [asset.asset_id]
    assert listed.items[0].last_successful_inputs["trip_dates"] == "下周末"


def test_existing_asset_rows_default_missing_inputs_to_empty_dict(tmp_path):
    service = build_service(tmp_path)
    asset = save_asset(service)

    with service.store._connect() as conn:
        conn.execute(
            """
            update personal_second_level_skill_assets
            set default_inputs_json='', last_successful_inputs_json=''
            where asset_id=?
            """,
            (asset.asset_id,),
        )

    detail = service.get_second_level_skill_asset(asset.asset_id, "user_a")

    assert isinstance(detail, PersonalAssetDetailResult)
    assert detail.asset.default_inputs == {}
    assert detail.asset.last_successful_inputs == {}


def test_save_rejects_inactive_second_level_definition(tmp_path):
    lifecycle = FakeLifecycle()
    lifecycle.definitions["sls_disabled"] = make_definition(
        "sls_disabled", status=SecondLevelSkillStatus.DISABLED
    )
    service = build_service(tmp_path, lifecycle)

    result = service.save_second_level_skill_asset(
        {
            "user_id": "user_a",
            "source_second_level_skill_id": "sls_disabled",
            "display_name": "Disabled Source",
        }
    )

    assert isinstance(result, PersonalAssetFailure)
    assert result.error_code == "SECOND_LEVEL_SKILL_NOT_REUSABLE"
    listed = service.list_second_level_skill_assets("user_a")
    assert isinstance(listed, PersonalAssetListResult)
    assert listed.items == []


def test_list_detail_update_disable_and_delete_are_user_scoped(tmp_path):
    service = build_service(tmp_path)
    asset = save_asset(service)
    other = service.save_second_level_skill_asset(
        {
            "user_id": "user_b",
            "source_second_level_skill_id": "sls_valid",
            "display_name": "Other User Asset",
        }
    )
    assert isinstance(other, PersonalAssetResult)

    listed = service.list_second_level_skill_assets("user_a")
    assert isinstance(listed, PersonalAssetListResult)
    assert [item.asset_id for item in listed.items] == [asset.asset_id]

    cross_user = service.get_second_level_skill_asset(asset.asset_id, "user_b")
    assert isinstance(cross_user, PersonalAssetFailure)
    assert cross_user.error_code == "PERSONAL_ASSET_NOT_FOUND"

    detail = service.get_second_level_skill_asset(asset.asset_id, "user_a")
    assert isinstance(detail, PersonalAssetDetailResult)
    assert detail.asset.source_second_level_skill_id == "sls_valid"

    updated = service.update_second_level_skill_asset(
        asset.asset_id,
        "user_a",
        {
            "display_name": "Updated Weather",
            "description": "Updated description",
            "tags": ["updated"],
        },
    )
    assert isinstance(updated, PersonalAssetResult)
    assert updated.asset.display_name == "Updated Weather"
    assert updated.asset.description == "Updated description"
    assert updated.asset.tags == ["updated"]
    assert updated.asset.source_second_level_skill_id == "sls_valid"
    assert updated.asset.updated_at >= asset.updated_at

    disabled = service.disable_second_level_skill_asset(asset.asset_id, "user_a")
    assert isinstance(disabled, PersonalAssetResult)
    assert disabled.asset.status == PersonalAssetStatus.DISABLED

    deleted = service.delete_second_level_skill_asset(asset.asset_id, "user_a")
    assert isinstance(deleted, PersonalAssetResult)
    missing = service.get_second_level_skill_asset(asset.asset_id, "user_a")
    assert isinstance(missing, PersonalAssetFailure)


@pytest.mark.asyncio
async def test_active_asset_executes_referenced_second_level_skill(tmp_path):
    lifecycle = FakeLifecycle()
    service = build_service(tmp_path, lifecycle)
    asset = save_asset(service)

    result = await service.execute_second_level_skill_asset(
        {
            "asset_id": asset.asset_id,
            "user_id": "user_a",
            "inputs": {"query": "Shanghai weather"},
            "source_run_id": "run_parent",
        }
    )

    assert isinstance(result, PersonalAssetExecutionResult)
    assert result.execution.second_level_skill_id == "sls_valid"
    assert result.execution.run_id == "run_personal_space_execution"
    assert lifecycle.execute_calls == [
        {
            "second_level_skill_id": "sls_valid",
            "inputs": {"query": "Shanghai weather"},
            "user_id": "user_a",
            "source_run_id": "run_parent",
        }
    ]


@pytest.mark.asyncio
async def test_disabled_asset_execution_fails_before_delegation(tmp_path):
    lifecycle = FakeLifecycle()
    service = build_service(tmp_path, lifecycle)
    asset = save_asset(service)
    service.disable_second_level_skill_asset(asset.asset_id, "user_a")

    result = await service.execute_second_level_skill_asset(
        {
            "asset_id": asset.asset_id,
            "user_id": "user_a",
            "inputs": {"query": "Shanghai weather"},
        }
    )

    assert isinstance(result, PersonalAssetFailure)
    assert result.stage == PersonalAssetFailureStage.ASSET_INACTIVE
    assert lifecycle.execute_calls == []
