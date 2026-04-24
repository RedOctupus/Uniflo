"""Public API draft for the data_ingest module.

This file is a collaboration contract for module owners. It lists the
recommended external boundary for ``modules.data_ingest`` without changing
current runtime behavior.

Status: planned / recommended boundary
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from modules.data_ingest.skill_registry import SkillBundle
    from shared.schemas.skill_creation import (
        SkillCreationFailure,
        SkillCreationRequest,
        SkillCreationResult,
    )
    from shared.schemas.skill_acquisition import (
        SkillAcquisitionRequest,
        SkillAcquisitionResult,
    )
    from shared.schemas.second_level_skill import (
        SecondLevelSkillAssemblyRequest,
        SecondLevelSkillAssemblyResult,
        SecondLevelSkillDefinition,
        SecondLevelSkillExecutionRequest,
        SecondLevelSkillExecutionResult,
        SecondLevelSkillFailure,
    )
    from shared.schemas.data_result import DataResult
    from shared.schemas.skill_manifest import SkillManifest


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
    """Recommended registry query entry for cross-module usage."""
    from modules.data_ingest.skill_registry import skill_library

    return skill_library.list_manifests(**filters)


def load_skill_bundle(skill_id: str) -> "SkillBundle":
    """Recommended skill asset loading entry for cross-module usage."""
    from modules.data_ingest.skill_registry import skill_library

    return skill_library.load_bundle(skill_id)


def register_skill(bundle: "SkillBundle", **kwargs: Any) -> "SkillManifest":
    """Recommended skill registration entry after download or local creation."""
    from modules.data_ingest.skill_registry import skill_library

    return skill_library.register(bundle, **kwargs)


def create_skill(**definition: Any) -> "SkillBundle":
    """Recommended skill creation entry."""
    from modules.data_ingest.skill_registry import skill_factory

    return skill_factory.create_skill(**definition)


async def create_skill_with_framework(
    request: "SkillCreationRequest | dict[str, Any]",
) -> "SkillCreationResult | SkillCreationFailure":
    """Recommended formal creation framework entry for controlled local skill creation."""
    from modules.data_ingest.skill_registry import skill_creation_service

    return await skill_creation_service.create_skill(request)


async def acquire_first_level_skill(
    request: "SkillAcquisitionRequest | dict[str, Any]",
) -> "SkillAcquisitionResult":
    """Recommended first-level skill retrieval/acquisition entry."""
    from modules.data_ingest.skill_registry import skill_acquisition_service

    return await skill_acquisition_service.acquire_first_level_skill(request)


async def assemble_second_level_skill(
    request: "SecondLevelSkillAssemblyRequest | dict[str, Any]",
) -> "SecondLevelSkillAssemblyResult | SecondLevelSkillFailure":
    """Recommended second-level minimum assembly entry."""
    from modules.data_ingest.skill_registry import second_level_skill_service

    return await second_level_skill_service.assemble(request)


def load_second_level_skill(
    second_level_skill_id: str,
) -> "SecondLevelSkillDefinition":
    """Load a local executable second-level skill definition."""
    from modules.data_ingest.skill_registry import second_level_skill_service

    return second_level_skill_service.load(second_level_skill_id)


async def execute_second_level_skill(
    request: "SecondLevelSkillExecutionRequest | dict[str, Any]",
) -> "SecondLevelSkillExecutionResult | SecondLevelSkillFailure":
    """Execute a local second-level skill through its minimum execution entry."""
    from modules.data_ingest.skill_registry import second_level_skill_service

    return await second_level_skill_service.execute(request)


INTERNALS_NOT_RECOMMENDED = (
    "modules.data_ingest.core.connectors",
    "modules.data_ingest.core.service",
    "modules.data_ingest.skill_registry.registry",
)

CURRENT_ENTRYPOINTS = (
    "modules.data_ingest.public_api",
    "shared.schemas.data_result",
)
