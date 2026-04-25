from typing import Any, Dict, Optional
from urllib.parse import quote

from modules.skill_lifecycle.providers.skillsmp_client import skillsmp_request_json
from modules.skill_lifecycle.skill_registry.registry import skill_library
from modules.skill_lifecycle.skill_registry.sources.base import BaseSkillSource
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
        data: Dict[str, Any] = {}
        for url in (
            f"/api/skills?search={quote(query)}&limit={max(1, int(limit or 5))}",
            f"/api/v1/skills/search?q={quote(query)}",
        ):
            try:
                data = skillsmp_request_json(url)
            except Exception:
                data = {}
            if self._extract_skills(data):
                break

        skills = self._extract_skills(data)
        skills = skills[: max(1, limit)]

        items = []
        for skill in skills:
            if not isinstance(skill, dict):
                continue
            source_ref = (
                skill.get("githubUrl")
                or skill.get("github_url")
                or skill.get("sourceRef")
                or skill.get("source_ref")
                or skill.get("package")
                or skill.get("name")
                or skill.get("id")
            )
            items.append(
                SearchResultItem(
                    source_type=self.source_type,
                    source_ref=str(source_ref or ""),
                    name=skill.get("name", "Unknown"),
                    description=skill.get("description", ""),
                    github_url=skill.get("githubUrl") or skill.get("github_url"),
                    skill_url=skill.get("skillUrl") or skill.get("skill_url"),
                    state=SkillSourceState.INSTALLABLE,
                    metadata=skill,
                )
            )
        meta = data.get("meta") or data.get("pagination") or {}

        return SearchResultSchema(
            query=query,
            items=items,
            meta=meta,
        )

    @staticmethod
    def _extract_skills(data: Dict[str, Any]) -> list[Any]:
        if not isinstance(data, dict):
            return []
        candidates = data.get("skills")
        if candidates is None:
            candidates = data.get("data", {}).get("skills", [])
        return candidates if isinstance(candidates, list) else []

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
                candidate_name=kwargs.get("candidate_name", ""),
                candidate_description=kwargs.get("candidate_description", ""),
                need_terms=kwargs.get("need_terms", []),
            )
            return InstallResultSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                skill_id=manifest.skill_id,
                installed_path=manifest.skill_dir or "",
                state=SkillSourceState.RUNNABLE,
                metadata={
                    "candidate_name": kwargs.get("candidate_name", ""),
                    "candidate_description": kwargs.get("candidate_description", ""),
                    "need_terms": kwargs.get("need_terms", []),
                    "manifest_name": manifest.name,
                    "manifest_description": manifest.description,
                    "manifest_platform": manifest.platform,
                    "manifest_category": manifest.category,
                },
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
