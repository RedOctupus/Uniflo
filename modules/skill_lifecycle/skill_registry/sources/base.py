from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from shared.schemas.skill_source import (
    EligibilityCheckSchema,
    InspectResultSchema,
    InstallResultSchema,
    SearchResultSchema,
    SkillSourceType,
)


class BaseSkillSource(ABC):
    @property
    @abstractmethod
    def source_type(self) -> SkillSourceType:
        pass

    @abstractmethod
    async def search(
        self, query: str, limit: int = 5, **kwargs: Any
    ) -> SearchResultSchema:
        """Search for skills in this source."""
        pass

    @abstractmethod
    async def inspect(self, source_ref: str, **kwargs: Any) -> InspectResultSchema:
        """Get detailed information about a specific skill from this source."""
        pass

    @abstractmethod
    async def install(self, source_ref: str, **kwargs: Any) -> InstallResultSchema:
        """Install a skill from this source."""
        pass

    @abstractmethod
    async def check_eligibility(
        self, source_ref: str, **kwargs: Any
    ) -> EligibilityCheckSchema:
        """Check if a skill is eligible to run (runnable) from this source."""
        pass
