"""Public API for skill lifecycle operations.

This module owns skill registry, local library, creation, acquisition, source
provider, usability, and second-level definition lifecycle boundaries.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from modules.skill_lifecycle.skill_registry import SkillBundle
    from shared.schemas.second_level_skill import (
        SecondLevelSkillAssemblyRequest,
        SecondLevelSkillAssemblyResult,
        SecondLevelSkillDefinition,
        SecondLevelSkillExecutionRequest,
        SecondLevelSkillExecutionResult,
        SecondLevelSkillFailure,
    )
    from shared.schemas.second_level_auto_composition import (
        SecondLevelAutoCompositionFailure,
        SecondLevelAutoCompositionRequest,
        SecondLevelAutoCompositionResult,
    )
    from shared.schemas.natural_language_routing import (
        NaturalLanguageRouteFailure,
        NaturalLanguageRouteRequest,
        NaturalLanguageRouteResult,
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
    from shared.schemas.skill_manifest import SkillManifest


def list_skill_manifests(**filters: Any) -> list["SkillManifest"]:
    """List local skill manifests."""
    from modules.skill_lifecycle.skill_registry import skill_library

    return skill_library.list_manifests(**filters)


def load_skill_bundle(skill_id: str) -> "SkillBundle":
    """Load a local skill bundle."""
    from modules.skill_lifecycle.skill_registry import skill_library

    return skill_library.load_bundle(skill_id)


def register_skill(bundle: "SkillBundle", **kwargs: Any) -> "SkillManifest":
    """Register a local skill bundle."""
    from modules.skill_lifecycle.skill_registry import skill_library

    return skill_library.register(bundle, **kwargs)


def create_skill(**definition: Any) -> "SkillBundle":
    """Create and persist a local skill via the factory path."""
    from modules.skill_lifecycle.skill_registry import skill_factory

    return skill_factory.create_skill(**definition)


async def create_skill_with_framework(
    request: "SkillCreationRequest | dict[str, Any]",
) -> "SkillCreationResult | SkillCreationFailure":
    """Run governed P2-1 controlled local skill creation."""
    from modules.skill_lifecycle.skill_registry import skill_creation_service

    return await skill_creation_service.create_skill(request)


async def acquire_first_level_skill(
    request: "SkillAcquisitionRequest | dict[str, Any]",
) -> "SkillAcquisitionResult":
    """Run P2-2 first-level skill acquisition."""
    from modules.skill_lifecycle.skill_registry import skill_acquisition_service

    return await skill_acquisition_service.acquire_first_level_skill(request)


async def assemble_second_level_skill(
    request: "SecondLevelSkillAssemblyRequest | dict[str, Any]",
) -> "SecondLevelSkillAssemblyResult | SecondLevelSkillFailure":
    """Assemble a minimum executable second-level skill definition."""
    from modules.skill_lifecycle.skill_registry import second_level_skill_service

    return await second_level_skill_service.assemble(request)


def load_second_level_skill(
    second_level_skill_id: str,
) -> "SecondLevelSkillDefinition":
    """Load a persisted executable second-level skill definition."""
    from modules.skill_lifecycle.skill_registry import second_level_skill_service

    return second_level_skill_service.load(second_level_skill_id)


async def execute_second_level_skill(
    request: "SecondLevelSkillExecutionRequest | dict[str, Any]",
) -> "SecondLevelSkillExecutionResult | SecondLevelSkillFailure":
    """Execute a persisted minimum second-level skill definition."""
    from modules.skill_lifecycle.skill_registry import second_level_skill_service

    return await second_level_skill_service.execute(request)


async def auto_compose_second_level_skill(
    request: "SecondLevelAutoCompositionRequest | dict[str, Any]",
) -> "SecondLevelAutoCompositionResult | SecondLevelAutoCompositionFailure":
    """Run P2-5 second-level skill automatic composition, validation, and save."""
    from modules.skill_lifecycle.skill_registry.auto_composition_service import (
        second_level_auto_composition_service,
    )

    return await second_level_auto_composition_service.auto_compose(request)


async def route_natural_language_interaction(
    request: "NaturalLanguageRouteRequest | dict[str, Any]",
) -> "NaturalLanguageRouteResult | NaturalLanguageRouteFailure":
    """Run P2-6A natural-language main interaction routing."""
    from modules.skill_lifecycle.skill_registry.natural_language_routing_service import (
        natural_language_routing_service,
    )

    return await natural_language_routing_service.route(request)


CURRENT_ENTRYPOINTS = (
    "modules.skill_lifecycle.public_api",
    "modules.skill_lifecycle",
)

COMPATIBILITY_ENTRYPOINTS = (
    "modules.data_ingest.public_api",
    "modules.data_ingest.skill_registry",
)

INTERNALS_NOT_RECOMMENDED = (
    "modules.skill_lifecycle.skill_registry.registry",
    "modules.skill_lifecycle.skill_registry.sources",
    "modules.skill_lifecycle.providers.skillsmp_client",
)
