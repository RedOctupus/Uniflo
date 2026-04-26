from typing import Any, Dict, Optional

from modules.skill_lifecycle.skill_registry.parser_utils import extract_front_matter_value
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


class GithubSkillSource(BaseSkillSource):
    @property
    def source_type(self) -> SkillSourceType:
        return SkillSourceType.GITHUB

    async def search(
        self, query: str, limit: int = 5, **kwargs: Any
    ) -> SearchResultSchema:
        # GitHub search is not fully implemented for skills directly, we usually just pass a URL.
        # This is a stub for GitHub source search.
        return SearchResultSchema(
            query=query,
            items=[],
            meta={"message": "GitHub search by keyword is not supported directly."},
        )

    async def inspect(self, source_ref: str, **kwargs: Any) -> InspectResultSchema:
        from modules.skill_lifecycle.providers.skillsmp_client import (
            load_skill_md_from_github,
        )

        # source_ref is a github URL
        try:
            markdown = load_skill_md_from_github(source_ref)
            name = extract_front_matter_value(markdown, "name") or "Unknown"
            description = (
                extract_front_matter_value(markdown, "description") or "GitHub Skill"
            )
            return InspectResultSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                name=name,
                description=description,
                github_url=source_ref,
                state=SkillSourceState.INSTALLABLE,
                metadata={"source_ref": source_ref},
            )
        except Exception as e:
            return InspectResultSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                name="Unknown",
                description="Failed to fetch SKILL.md from GitHub",
                state=SkillSourceState.BLOCKED,
                metadata={"error": str(e)},
            )

    async def install(self, source_ref: str, **kwargs: Any) -> InstallResultSchema:
        try:
            platform = kwargs.get("platform", "generic")
            category = kwargs.get("category", "tools")
            target_library = kwargs.get("target_library") or skill_library
            manifest = await target_library.install_remote_skill(
                platform=platform,
                category=category,
                source_type="github",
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
        from modules.skill_lifecycle.providers.skillsmp_client import (
            load_skill_md_from_github,
        )

        # For GitHub, we consider it installable if it has SKILL.md with code blocks.
        # But it is not runnable until actually installed.
        try:
            markdown = load_skill_md_from_github(source_ref)
            if (
                "```bash" in markdown
                or "```python" in markdown
                or "```json" in markdown
            ):
                return EligibilityCheckSchema(
                    source_type=self.source_type,
                    source_ref=source_ref,
                    is_runnable=False,
                    state=SkillSourceState.INSTALLABLE,
                )
            else:
                return EligibilityCheckSchema(
                    source_type=self.source_type,
                    source_ref=source_ref,
                    is_runnable=False,
                    state=SkillSourceState.BLOCKED,
                    errors=["SKILL.md does not contain executable code blocks."],
                )
        except Exception as e:
            return EligibilityCheckSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                is_runnable=False,
                state=SkillSourceState.BLOCKED,
                errors=[str(e)],
            )
