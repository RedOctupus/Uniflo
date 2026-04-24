from __future__ import annotations

from typing import Any

from modules.personal_space.service import PersonalSpaceService
from shared.schemas.personal_space import (
    ExecutePersonalAssetRequest,
    PersonalAssetDetailResult,
    PersonalAssetExecutionResult,
    PersonalAssetFailure,
    PersonalAssetListResult,
    PersonalAssetResult,
    SavePersonalAssetRequest,
    UpdatePersonalAssetRequest,
)


personal_space_service = PersonalSpaceService()


def save_second_level_skill_asset(
    request: SavePersonalAssetRequest | dict[str, Any],
) -> PersonalAssetResult | PersonalAssetFailure:
    return personal_space_service.save_second_level_skill_asset(request)


def list_second_level_skill_assets(
    user_id: str,
) -> PersonalAssetListResult | PersonalAssetFailure:
    return personal_space_service.list_second_level_skill_assets(user_id)


def get_second_level_skill_asset(
    asset_id: str, user_id: str
) -> PersonalAssetDetailResult | PersonalAssetFailure:
    return personal_space_service.get_second_level_skill_asset(asset_id, user_id)


def update_second_level_skill_asset(
    asset_id: str,
    user_id: str,
    request: UpdatePersonalAssetRequest | dict[str, Any],
) -> PersonalAssetResult | PersonalAssetFailure:
    return personal_space_service.update_second_level_skill_asset(
        asset_id, user_id, request
    )


def disable_second_level_skill_asset(
    asset_id: str, user_id: str
) -> PersonalAssetResult | PersonalAssetFailure:
    return personal_space_service.disable_second_level_skill_asset(asset_id, user_id)


def delete_second_level_skill_asset(
    asset_id: str, user_id: str
) -> PersonalAssetResult | PersonalAssetFailure:
    return personal_space_service.delete_second_level_skill_asset(asset_id, user_id)


async def execute_second_level_skill_asset(
    request: ExecutePersonalAssetRequest | dict[str, Any],
) -> PersonalAssetExecutionResult | PersonalAssetFailure:
    return await personal_space_service.execute_second_level_skill_asset(request)


__all__ = [
    "delete_second_level_skill_asset",
    "disable_second_level_skill_asset",
    "execute_second_level_skill_asset",
    "get_second_level_skill_asset",
    "list_second_level_skill_assets",
    "personal_space_service",
    "save_second_level_skill_asset",
    "update_second_level_skill_asset",
]

