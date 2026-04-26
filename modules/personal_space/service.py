from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Optional

from pydantic import ValidationError

from modules.personal_space.store import PersonalSpaceStore
from shared.schemas.personal_space import (
    ExecutePersonalAssetRequest,
    PersonalAssetDetailResult,
    PersonalAssetExecutionResult,
    PersonalAssetFailure,
    PersonalAssetFailureStage,
    PersonalAssetListResult,
    PersonalAssetResult,
    PersonalAssetStatus,
    PersonalSpaceSecondLevelSkillAsset,
    SavePersonalAssetRequest,
    UpdatePersonalAssetRequest,
)
from shared.schemas.second_level_skill import (
    SecondLevelSkillDefinition,
    SecondLevelSkillExecutionResult,
    SecondLevelSkillFailure,
    SecondLevelSkillStatus,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


LoadSecondLevelSkill = Callable[[str], SecondLevelSkillDefinition]
ExecuteSecondLevelSkill = Callable[[dict[str, Any]], Awaitable[SecondLevelSkillExecutionResult | SecondLevelSkillFailure]]


class PersonalSpaceService:
    def __init__(
        self,
        *,
        store: Optional[PersonalSpaceStore] = None,
        load_second_level_skill: Optional[LoadSecondLevelSkill] = None,
        execute_second_level_skill: Optional[ExecuteSecondLevelSkill] = None,
    ) -> None:
        self.store = store or PersonalSpaceStore()
        self._load_second_level_skill = load_second_level_skill
        self._execute_second_level_skill = execute_second_level_skill

    def save_second_level_skill_asset(
        self, request: SavePersonalAssetRequest | dict[str, Any]
    ) -> PersonalAssetResult | PersonalAssetFailure:
        try:
            payload = (
                request
                if isinstance(request, SavePersonalAssetRequest)
                else SavePersonalAssetRequest(**request)
            )
        except (ValidationError, ValueError) as exc:
            return self._failure(
                PersonalAssetFailureStage.CONTRACT_VALIDATION_FAILED,
                "INVALID_SAVE_REQUEST",
                "Personal asset save request is invalid.",
                {"reason": self._safe_error(exc)},
                recoverable=True,
            )

        definition = self._load_definition(payload.source_second_level_skill_id)
        if isinstance(definition, PersonalAssetFailure):
            return definition
        if definition.status != SecondLevelSkillStatus.ACTIVE:
            return self._failure(
                PersonalAssetFailureStage.SECOND_LEVEL_VALIDATION_FAILED,
                "SECOND_LEVEL_SKILL_NOT_REUSABLE",
                "Referenced second-level skill is not active and reusable.",
                {
                    "source_second_level_skill_id": payload.source_second_level_skill_id,
                    "status": definition.status.value,
                },
                recoverable=True,
            )

        now = utc_now()
        asset = PersonalSpaceSecondLevelSkillAsset(
            asset_id=f"psa_{uuid.uuid4().hex[:12]}",
            user_id=payload.user_id,
            display_name=payload.display_name,
            description=payload.description,
            tags=payload.tags,
            status=PersonalAssetStatus.ACTIVE,
            source_second_level_skill_id=definition.second_level_skill_id,
            source_run_id=payload.source_run_id or definition.source_refs.source_run_id,
            assembly_run_id=payload.assembly_run_id,
            default_inputs=payload.default_inputs,
            last_successful_inputs=payload.last_successful_inputs,
            created_at=now,
            updated_at=now,
        )
        try:
            self.store.save(asset)
        except Exception as exc:
            return self._failure(
                PersonalAssetFailureStage.PERSISTENCE_FAILED,
                "PERSONAL_ASSET_PERSISTENCE_FAILED",
                "Failed to persist personal asset.",
                {"reason": self._safe_error(exc)},
                recoverable=True,
            )
        return PersonalAssetResult(asset=asset)

    def list_second_level_skill_assets(
        self, user_id: str
    ) -> PersonalAssetListResult | PersonalAssetFailure:
        if not user_id:
            return self._failure(
                PersonalAssetFailureStage.CONTRACT_VALIDATION_FAILED,
                "USER_ID_REQUIRED",
                "user_id is required.",
                recoverable=True,
            )
        return PersonalAssetListResult(items=self.store.list_by_user(user_id))

    def get_second_level_skill_asset(
        self, asset_id: str, user_id: str
    ) -> PersonalAssetDetailResult | PersonalAssetFailure:
        asset = self.store.get(asset_id, user_id)
        if asset is None:
            return self._not_found(asset_id, user_id)
        return PersonalAssetDetailResult(asset=asset)

    def update_second_level_skill_asset(
        self,
        asset_id: str,
        user_id: str,
        request: UpdatePersonalAssetRequest | dict[str, Any],
    ) -> PersonalAssetResult | PersonalAssetFailure:
        try:
            payload = (
                request
                if isinstance(request, UpdatePersonalAssetRequest)
                else UpdatePersonalAssetRequest(**request)
            )
        except (ValidationError, ValueError) as exc:
            return self._failure(
                PersonalAssetFailureStage.CONTRACT_VALIDATION_FAILED,
                "INVALID_UPDATE_REQUEST",
                "Personal asset update request is invalid.",
                {"reason": self._safe_error(exc)},
                recoverable=True,
            )
        asset = self.store.update(
            asset_id,
            user_id,
            display_name=payload.display_name,
            description=payload.description,
            tags=payload.tags,
        )
        if asset is None:
            return self._not_found(asset_id, user_id)
        return PersonalAssetResult(asset=asset)

    def disable_second_level_skill_asset(
        self, asset_id: str, user_id: str
    ) -> PersonalAssetResult | PersonalAssetFailure:
        asset = self.store.disable(asset_id, user_id)
        if asset is None:
            return self._not_found(asset_id, user_id)
        return PersonalAssetResult(asset=asset)

    def delete_second_level_skill_asset(
        self, asset_id: str, user_id: str
    ) -> PersonalAssetResult | PersonalAssetFailure:
        asset = self.store.get(asset_id, user_id)
        if asset is None:
            return self._not_found(asset_id, user_id)
        deleted = self.store.delete(asset_id, user_id)
        if not deleted:
            return self._not_found(asset_id, user_id)
        return PersonalAssetResult(asset=asset)

    async def execute_second_level_skill_asset(
        self, request: ExecutePersonalAssetRequest | dict[str, Any]
    ) -> PersonalAssetExecutionResult | PersonalAssetFailure:
        try:
            payload = (
                request
                if isinstance(request, ExecutePersonalAssetRequest)
                else ExecutePersonalAssetRequest(**request)
            )
        except (ValidationError, ValueError) as exc:
            return self._failure(
                PersonalAssetFailureStage.CONTRACT_VALIDATION_FAILED,
                "INVALID_EXECUTION_REQUEST",
                "Personal asset execution request is invalid.",
                {"reason": self._safe_error(exc)},
                recoverable=True,
            )
        asset = self.store.get(payload.asset_id, payload.user_id)
        if asset is None:
            return self._not_found(payload.asset_id, payload.user_id)
        if asset.status != PersonalAssetStatus.ACTIVE:
            return self._failure(
                PersonalAssetFailureStage.ASSET_INACTIVE,
                "PERSONAL_ASSET_DISABLED",
                "Personal asset is disabled and cannot be executed.",
                {"asset_id": payload.asset_id, "status": asset.status.value},
                recoverable=True,
            )

        execute = self._get_execute()
        try:
            result = await execute(
                {
                    "second_level_skill_id": asset.source_second_level_skill_id,
                    "inputs": payload.inputs,
                    "user_id": payload.user_id,
                    "source_run_id": payload.source_run_id or asset.source_run_id,
                }
            )
        except Exception as exc:
            return self._failure(
                PersonalAssetFailureStage.EXECUTION_FAILED,
                "PERSONAL_ASSET_EXECUTION_FAILED",
                "Personal asset execution failed before a second-level result was returned.",
                {"reason": self._safe_error(exc)},
                recoverable=True,
            )
        return PersonalAssetExecutionResult(asset=asset, execution=result)

    def _load_definition(
        self, second_level_skill_id: str
    ) -> SecondLevelSkillDefinition | PersonalAssetFailure:
        load = self._get_load()
        try:
            return load(second_level_skill_id)
        except Exception as exc:
            return self._failure(
                PersonalAssetFailureStage.SECOND_LEVEL_VALIDATION_FAILED,
                "SECOND_LEVEL_SKILL_NOT_FOUND",
                "Referenced second-level skill could not be loaded.",
                {
                    "source_second_level_skill_id": second_level_skill_id,
                    "reason": self._safe_error(exc),
                },
                recoverable=True,
            )

    def _get_load(self) -> LoadSecondLevelSkill:
        if self._load_second_level_skill is not None:
            return self._load_second_level_skill
        from modules.skill_lifecycle.public_api import load_second_level_skill

        return load_second_level_skill

    def _get_execute(self) -> ExecuteSecondLevelSkill:
        if self._execute_second_level_skill is not None:
            return self._execute_second_level_skill
        from modules.skill_lifecycle.public_api import execute_second_level_skill

        return execute_second_level_skill

    def _not_found(self, asset_id: str, user_id: str) -> PersonalAssetFailure:
        return self._failure(
            PersonalAssetFailureStage.ASSET_NOT_FOUND,
            "PERSONAL_ASSET_NOT_FOUND",
            "Personal asset was not found for the requested user.",
            {"asset_id": asset_id, "user_id": user_id},
            recoverable=True,
        )

    def _failure(
        self,
        stage: PersonalAssetFailureStage,
        error_code: str,
        message: str,
        details: Optional[dict[str, Any]] = None,
        *,
        recoverable: bool = False,
    ) -> PersonalAssetFailure:
        return PersonalAssetFailure(
            stage=stage,
            error_code=error_code,
            message=message,
            details=details or {},
            recoverable=recoverable,
        )

    def _safe_error(self, exc: Exception) -> str:
        return str(exc).splitlines()[0][:300]
