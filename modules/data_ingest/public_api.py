"""Public API for the data_ingest module.

Data ingest owns connector/adapter/DataResult fetch behavior. Skill lifecycle
helpers remain here only as compatibility forwarders; new code should import
them from ``modules.skill_lifecycle.public_api``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from shared.schemas.second_level_skill import (
        SecondLevelSkillAssemblyRequest,
        SecondLevelSkillAssemblyResult,
        SecondLevelSkillDefinition,
        SecondLevelSkillExecutionRequest,
        SecondLevelSkillExecutionResult,
        SecondLevelSkillFailure,
    )
    from shared.schemas.skill_acquisition import (
        SkillAcquisitionRequest,
        SkillAcquisitionResult,
    )
    from shared.schemas.skill_creation import (
        SkillCreationFailure,
        SkillCreationRequest,
        SkillCreationResult,
    )
    from shared.schemas.data_result import DataResult
    from shared.schemas.skill_manifest import SkillManifest
    from modules.skill_lifecycle.skill_registry import SkillBundle


async def fetch(
    *,
    platform: str,
    category: str,
    query: str,
    **kwargs: Any,
) -> "DataResult":
    """Recommended data ingest entry.

    This is the actual entrypoint. Implementers may back it with tools, services,
    or connectors, as long as it returns ``DataResult``.
    """
    from modules.data_ingest.core.models import FetchContext
    from modules.data_ingest.core.service import data_ingest_service

    context = kwargs.get("context")
    if context and not isinstance(context, FetchContext):
        context = (
            FetchContext(**context) if isinstance(context, dict) else FetchContext()
        )

    return await data_ingest_service.fetch(
        platform=platform,
        category=category,
        query=query,
        context=context,
    )


def list_skill_manifests(**filters: Any) -> list["SkillManifest"]:
    """Compatibility skill registry query entry."""
    from modules.skill_lifecycle.public_api import list_skill_manifests

    return list_skill_manifests(**filters)


def load_skill_bundle(skill_id: str) -> "SkillBundle":
    """Compatibility skill asset loading entry."""
    from modules.skill_lifecycle.public_api import load_skill_bundle

    return load_skill_bundle(skill_id)


def register_skill(bundle: "SkillBundle", **kwargs: Any) -> "SkillManifest":
    """Compatibility skill registration entry."""
    from modules.skill_lifecycle.public_api import register_skill

    return register_skill(bundle, **kwargs)


def create_skill(**definition: Any) -> "SkillBundle":
    """Compatibility skill factory creation entry."""
    from modules.skill_lifecycle.public_api import create_skill

    return create_skill(**definition)


async def create_skill_with_framework(
    request: "SkillCreationRequest | dict[str, Any]",
) -> "SkillCreationResult | SkillCreationFailure":
    """Compatibility formal creation framework entry."""
    from modules.skill_lifecycle.public_api import create_skill_with_framework

    return await create_skill_with_framework(request)


async def acquire_first_level_skill(
    request: "SkillAcquisitionRequest | dict[str, Any]",
) -> "SkillAcquisitionResult":
    """Compatibility first-level skill retrieval/acquisition entry."""
    from modules.skill_lifecycle.public_api import acquire_first_level_skill

    return await acquire_first_level_skill(request)


async def assemble_second_level_skill(
    request: "SecondLevelSkillAssemblyRequest | dict[str, Any]",
) -> "SecondLevelSkillAssemblyResult | SecondLevelSkillFailure":
    """Compatibility second-level minimum assembly entry."""
    from modules.skill_lifecycle.public_api import assemble_second_level_skill

    return await assemble_second_level_skill(request)


def load_second_level_skill(
    second_level_skill_id: str,
) -> "SecondLevelSkillDefinition":
    """Compatibility second-level definition load entry."""
    from modules.skill_lifecycle.public_api import load_second_level_skill

    return load_second_level_skill(second_level_skill_id)


async def execute_second_level_skill(
    request: "SecondLevelSkillExecutionRequest | dict[str, Any]",
) -> "SecondLevelSkillExecutionResult | SecondLevelSkillFailure":
    """Compatibility second-level execution entry."""
    from modules.skill_lifecycle.public_api import execute_second_level_skill

    return await execute_second_level_skill(request)


INTERNALS_NOT_RECOMMENDED = (
    "modules.data_ingest.core.connectors",
    "modules.data_ingest.core.service",
)

CURRENT_ENTRYPOINTS = (
    "modules.data_ingest.public_api",
    "shared.schemas.data_result",
)

COMPATIBILITY_ENTRYPOINTS = (
    "modules.skill_lifecycle.public_api",
)
