from modules.skill_lifecycle.skill_registry.factory import SkillFactory, skill_factory
from modules.skill_lifecycle.skill_registry.models import (
    SkillCapabilityManifest,
    SkillBundle,
    SkillManifest,
    SkillStatus,
)
from modules.skill_lifecycle.skill_registry.registry import LocalSkillLibrary, skill_library
from modules.skill_lifecycle.skill_registry.sources.manager import skill_source_manager

__all__ = [
    "LocalSkillLibrary",
    "SkillAcquisitionService",
    "SkillCapabilityManifest",
    "SkillBundle",
    "SkillCreationService",
    "SkillFactory",
    "SkillManifest",
    "SkillStatus",
    "skill_acquisition_service",
    "skill_creation_service",
    "second_level_skill_service",
    "skill_factory",
    "skill_library",
    "skill_source_manager",
]


def __getattr__(name: str):
    if name in {"SkillAcquisitionService", "skill_acquisition_service"}:
        from modules.skill_lifecycle.skill_registry.acquisition_service import (
            SkillAcquisitionService,
            skill_acquisition_service,
        )

        if name == "SkillAcquisitionService":
            return SkillAcquisitionService
        return skill_acquisition_service
    if name in {"SkillCreationService", "skill_creation_service"}:
        from modules.skill_lifecycle.skill_registry.creation_service import (
            SkillCreationService,
            skill_creation_service,
        )

        if name == "SkillCreationService":
            return SkillCreationService
        return skill_creation_service
    if name in {"SecondLevelSkillService", "second_level_skill_service"}:
        from modules.skill_lifecycle.skill_registry.second_level_service import (
            SecondLevelSkillService,
            second_level_skill_service,
        )

        if name == "SecondLevelSkillService":
            return SecondLevelSkillService
        return second_level_skill_service
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
