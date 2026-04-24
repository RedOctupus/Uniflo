from typing import Any, Dict, Optional
from urllib.parse import quote

from modules.data_ingest.providers.skillsmp_client import skillsmp_request_json
from modules.data_ingest.skill_registry.registry import skill_library
from modules.data_ingest.skill_registry.sources.base import BaseSkillSource
from shared.schemas.skill_source import (
    EligibilityCheckSchema,
    InspectResultSchema,
    InstallResultSchema,
    SearchResultItem,
    SearchResultSchema,
    SkillSourceState,
    SkillSourceType,
)


class SkillsMPSource(BaseSkillSource):
    @property
    def source_type(self) -> SkillSourceType:
        return SkillSourceType.SKILLSMP

    async def search(
        self, query: str, limit: int = 5, **kwargs: Any
    ) -> SearchResultSchema:
        url = f"/api/v1/skills/search?q={quote(query)}"
        try:
            data = skillsmp_request_json(url)
        except Exception:
            data = {}

        skills = (
            data.get("data", {}).get("skills", []) if isinstance(data, dict) else []
        )
        if not isinstance(skills, list):
            skills = []
        skills = skills[: max(1, limit)]

        items = []
        for skill in skills:
            items.append(
                SearchResultItem(
                    source_type=self.source_type,
                    source_ref=skill.get("githubUrl") or skill.get("name"),
                    name=skill.get("name", "Unknown"),
                    description=skill.get("description", ""),
                    github_url=skill.get("githubUrl"),
                    skill_url=skill.get("skillUrl"),
                    state=SkillSourceState.INSTALLABLE,
                    metadata=skill,
                )
            )
        meta = data.get("meta", {}) if isinstance(data, dict) else {}

        return SearchResultSchema(
            query=query,
            items=items,
            meta=meta,
        )

    async def inspect(self, source_ref: str, **kwargs: Any) -> InspectResultSchema:
        # We can extract the repo name or skill name from the source_ref to do a better search
        query = source_ref
        if "github.com" in source_ref:
            query = source_ref.split("/")[-1]

        res = await self.search(query=query, limit=10)
        for item in res.items:
            if item.source_ref == source_ref:
                return InspectResultSchema(
                    source_type=self.source_type,
                    source_ref=item.source_ref,
                    name=item.name,
                    description=item.description,
                    github_url=item.github_url,
                    skill_url=item.skill_url,
                    state=SkillSourceState.INSTALLABLE,
                    metadata=item.metadata,
                )

        # If we couldn't find it exactly, but we got something
        if res.items:
            item = res.items[0]
            return InspectResultSchema(
                source_type=self.source_type,
                source_ref=item.source_ref,
                name=item.name,
                description=item.description,
                github_url=item.github_url,
                skill_url=item.skill_url,
                state=SkillSourceState.INSTALLABLE,
                metadata=item.metadata,
            )

        return InspectResultSchema(
            source_type=self.source_type,
            source_ref=source_ref,
            name="Unknown",
            description="Not found",
            state=SkillSourceState.BLOCKED,
        )

    async def install(self, source_ref: str, **kwargs: Any) -> InstallResultSchema:
        try:
            platform = kwargs.get("platform", "generic")
            category = kwargs.get("category", "tools")
            target_library = kwargs.get("target_library") or skill_library
            manifest = await target_library.install_remote_skill(
                platform=platform,
                category=category,
                source_type="skillsmp",
                source_ref=source_ref,
            )
            return InstallResultSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                skill_id=manifest.skill_id,
                installed_path=manifest.skill_dir or "",
                state=SkillSourceState.RUNNABLE,
            )
        except Exception as e:
            return InstallResultSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                skill_id="",
                installed_path="",
                state=SkillSourceState.BLOCKED,
                error=str(e),
            )

    async def check_eligibility(
        self, source_ref: str, **kwargs: Any
    ) -> EligibilityCheckSchema:
        # Before installation, we assume it's installable.
        # But it's not runnable until it's actually installed.
        return EligibilityCheckSchema(
            source_type=self.source_type,
            source_ref=source_ref,
            is_runnable=False,
            state=SkillSourceState.INSTALLABLE,
        )
