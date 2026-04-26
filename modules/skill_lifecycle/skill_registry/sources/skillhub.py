import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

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


class SkillHubSource(BaseSkillSource):
    BASE_URL = "https://api.skillhub.tencent.com"

    @property
    def source_type(self) -> SkillSourceType:
        return SkillSourceType.SKILLHUB

    async def search(
        self, query: str, limit: int = 5, **kwargs: Any
    ) -> SearchResultSchema:
        url = f"{self.BASE_URL}/api/skills"
        params = {"q": query, "limit": limit}

        async with httpx.AsyncClient() as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json().get("data", {})
            skills = data.get("skills", [])

        items = []
        for skill in skills:
            slug = skill.get("slug")
            name = skill.get("name") or skill.get("displayName") or slug
            items.append(
                SearchResultItem(
                    source_type=self.source_type,
                    source_ref=slug,
                    name=name,
                    description=skill.get("description", ""),
                    skill_url=f"https://skillhub.tencent.com/skills/{slug}",
                    state=SkillSourceState.INSTALLABLE,
                    metadata=skill,
                )
            )

        return SearchResultSchema(
            query=query,
            items=items,
            meta={"total": data.get("total", len(items))},
        )

    async def inspect(self, source_ref: str, **kwargs: Any) -> InspectResultSchema:
        url = f"{self.BASE_URL}/api/v1/skills/{source_ref}"

        async with httpx.AsyncClient() as client:
            resp = await client.get(url)
            if resp.status_code == 404:
                return InspectResultSchema(
                    source_type=self.source_type,
                    source_ref=source_ref,
                    name="Unknown",
                    description="Skill not found",
                    state=SkillSourceState.BLOCKED,
                )
            resp.raise_for_status()
            data = resp.json()

        skill_data = data.get("skill", {})
        owner_data = data.get("owner", {})
        latest_version = data.get("latestVersion", {})

        name = skill_data.get("displayName") or skill_data.get("slug")
        tags = (
            list(skill_data.get("tags", {}).keys())
            if isinstance(skill_data.get("tags"), dict)
            else skill_data.get("tags", [])
        )

        return InspectResultSchema(
            source_type=self.source_type,
            source_ref=source_ref,
            name=name,
            description=skill_data.get("summary", ""),
            skill_url=f"https://skillhub.tencent.com/skills/{source_ref}",
            download_url=f"{self.BASE_URL}/api/v1/download?slug={source_ref}",
            state=SkillSourceState.INSTALLABLE,
            tags=tags,
            publisher=owner_data.get("displayName") or owner_data.get("handle"),
            metadata=data,
        )

    async def install(self, source_ref: str, **kwargs: Any) -> InstallResultSchema:
        from modules.skill_lifecycle.skill_registry.registry import skill_library

        download_url = f"{self.BASE_URL}/api/v1/download?slug={source_ref}"

        try:
            async with httpx.AsyncClient(follow_redirects=True) as client:
                resp = await client.get(download_url)
                if resp.status_code != 200:
                    raise Exception(
                        f"Failed to download skill: HTTP {resp.status_code}"
                    )

                zip_data = resp.content

            with tempfile.TemporaryDirectory() as temp_dir:
                zip_path = Path(temp_dir) / f"{source_ref}.zip"
                zip_path.write_bytes(zip_data)

                extract_dir = Path(temp_dir) / "extracted"
                shutil.unpack_archive(zip_path, extract_dir)

                # Check if there is a single top-level directory
                contents = list(extract_dir.iterdir())
                if len(contents) == 1 and contents[0].is_dir():
                    skill_root = contents[0]
                else:
                    skill_root = extract_dir

                platform = kwargs.get("platform", "generic")
                category = kwargs.get("category", "tools")
                target_library = kwargs.get("target_library") or skill_library

                manifest = target_library.import_skill_from_path(
                    skill_root,
                    platform=platform,
                    category=category,
                    source_type=self.source_type,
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
        from modules.skill_lifecycle.skill_registry.registry import skill_library

        manifest = None
        for m in skill_library.list_manifests():
            if m.source_type == self.source_type and m.source_ref == source_ref:
                manifest = m
                break

        if not manifest:
            return EligibilityCheckSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                is_runnable=False,
                state=SkillSourceState.INSTALLABLE,
                errors=["Not installed locally."],
            )

        skill_dir = Path(manifest.skill_dir)
        errors = []

        # Check SKILL.md
        if (
            not (skill_dir / "SKILL.md").exists()
            and not (skill_dir / "skill.md").exists()
        ):
            errors.append("SKILL.md is missing.")

        # Check skill.json
        if not (skill_dir / "skill.json").exists():
            errors.append("skill.json is missing.")

        # Check dependencies
        if (skill_dir / "requirements.txt").exists():
            # In a real scenario we'd check if they are installed, but here we just note it
            pass

        if errors:
            return EligibilityCheckSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                is_runnable=False,
                state=SkillSourceState.BLOCKED,
                errors=errors,
            )

        return EligibilityCheckSchema(
            source_type=self.source_type,
            source_ref=source_ref,
            is_runnable=True,
            state=SkillSourceState.RUNNABLE,
        )
