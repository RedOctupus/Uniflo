import json
from typing import Any

from modules.skill_lifecycle.skill_registry.registry import LocalSkillLibrary, skill_library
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


class LocalSkillSource(BaseSkillSource):
    def __init__(self, library: LocalSkillLibrary | None = None) -> None:
        self.library = library or skill_library

    @property
    def source_type(self) -> SkillSourceType:
        return SkillSourceType.LOCAL

    async def search(
        self, query: str, limit: int = 5, **kwargs: Any
    ) -> SearchResultSchema:
        manifests = self.library.list_manifests()
        items = []
        for m in manifests:
            if (
                query.lower() in m.name.lower()
                or query.lower() in m.description.lower()
            ):
                items.append(
                    SearchResultItem(
                        source_type=self.source_type,
                        source_ref=m.skill_id,
                        name=m.name,
                        description=m.description,
                        state=SkillSourceState.RUNNABLE,
                        metadata={"category": m.category, "platform": m.platform},
                    )
                )

        items = items[:limit]
        return SearchResultSchema(query=query, items=items, meta={"total": len(items)})

    async def inspect(self, source_ref: str, **kwargs: Any) -> InspectResultSchema:
        try:
            manifest = self.library.get_manifest(source_ref)
            return InspectResultSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                name=manifest.name,
                description=manifest.description,
                state=SkillSourceState.RUNNABLE,
                tags=[manifest.category, manifest.platform],
                publisher=manifest.installed_by,
                metadata=manifest.model_dump(mode="json"),
            )
        except Exception as e:
            return InspectResultSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                name="Unknown",
                description="Failed to inspect",
                state=SkillSourceState.BLOCKED,
                metadata={"error": str(e)},
            )

    async def install(self, source_ref: str, **kwargs: Any) -> InstallResultSchema:
        # Local skills are already installed.
        try:
            manifest = self.library.get_manifest(source_ref)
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
        try:
            self.library.load_bundle(source_ref)
            return EligibilityCheckSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                is_runnable=True,
                state=SkillSourceState.RUNNABLE,
            )
        except Exception as e:
            return EligibilityCheckSchema(
                source_type=self.source_type,
                source_ref=source_ref,
                is_runnable=False,
                state=SkillSourceState.BLOCKED,
                errors=[str(e)],
            )
