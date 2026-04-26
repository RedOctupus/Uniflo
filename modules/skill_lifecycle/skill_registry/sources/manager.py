from __future__ import annotations

from typing import Any, Dict

from modules.skill_lifecycle.skill_registry.sources.base import BaseSkillSource
from modules.skill_lifecycle.skill_registry.sources.github import GithubSkillSource
from modules.skill_lifecycle.skill_registry.sources.local import LocalSkillSource
from modules.skill_lifecycle.skill_registry.sources.skillhub import SkillHubSource
from modules.skill_lifecycle.skill_registry.sources.skillsmp import SkillsMPSource
from shared.schemas.skill_source import SkillSourceType


class SkillSourceManager:
    def __init__(self):
        self._sources: Dict[SkillSourceType, BaseSkillSource] = {}
        self._register_default_sources()

    def _register_default_sources(self):
        self.register(LocalSkillSource())
        self.register(GithubSkillSource())
        self.register(SkillsMPSource())
        self.register(SkillHubSource())

    def register(self, source: BaseSkillSource):
        self._sources[source.source_type] = source

    def get_source(self, source_type: SkillSourceType | str) -> BaseSkillSource:
        st = SkillSourceType(source_type)
        if st not in self._sources:
            raise ValueError(f"Unknown source type: {st}")
        return self._sources[st]


skill_source_manager = SkillSourceManager()
