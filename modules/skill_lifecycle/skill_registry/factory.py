from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, Optional

from shared.utils.exceptions import ToolError

from modules.skill_lifecycle.skill_registry.models import (
    SkillCapabilityManifest,
    SkillBundle,
    SkillManifest,
    SkillStatus,
    utc_now_iso,
)
from modules.skill_lifecycle.skill_registry.registry import LocalSkillLibrary, skill_library


def _slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "skill"


class SkillFactory:
    def __init__(self, library: Optional[LocalSkillLibrary] = None) -> None:
        self.library = library or skill_library

    def build_skill_bundle(
        self,
        *,
        platform: str,
        category: str,
        description: str,
        adapter_spec: Optional[Dict[str, Any]] = None,
        name: Optional[str] = None,
        status: SkillStatus = SkillStatus.ACTIVE,
        capabilities: SkillCapabilityManifest | Dict[str, Any] | None = None,
        target_root: Path | None = None,
        source_type: str = "local_factory",
        source_ref: str = "",
        installed_by: str = "skill_factory",
    ) -> SkillBundle:
        target_base = target_root or self.library.root
        skill_id = f"{platform}_{category}_{_slugify(name or description or platform)}"
        target_dir = target_base / skill_id

        adapter_config = {"adapter_name": "mock", **(adapter_spec or {})}
        if "adapter_name" not in adapter_config:
            adapter_config["adapter_name"] = "mock"

        created_at = utc_now_iso()
        display_name = name or f"{platform}-{category}-collector"
        skill_definition = {
            "name": display_name,
            "description": description,
            "steps": [
                {
                    "id": "collect_data",
                    "tool": "data_ingest_fetch",
                    "args": {
                        "platform": platform,
                        "category": category,
                        "query": "{{query}}",
                        "ttl_seconds": 1800,
                        "adapter_name": adapter_config["adapter_name"],
                    },
                    "description": "Fetch public data and return DataResult JSON.",
                }
            ],
            "parameters": {
                "query": {"type": "string", "description": "User request or search query"}
            },
        }
        manifest = SkillManifest(
            skill_id=skill_id,
            name=display_name,
            platform=platform,
            category=category,
            created_at=created_at,
            updated_at=created_at,
            status=status,
            entrypoint="skill.json",
            output_schema="DataResult@v1",
            input_schema=skill_definition["parameters"],
            workflow_compatible=True,
            description=description,
            adapter_name=adapter_config["adapter_name"],
            capabilities=capabilities,
            source_type=source_type,
            source_ref=source_ref,
            installed_at=created_at,
            installed_by=installed_by,
            skill_dir=str(target_dir),
        )
        skill_markdown = self._render_skill_markdown(manifest, skill_definition)
        return SkillBundle(
            manifest=manifest,
            skill_markdown=skill_markdown,
            skill_definition=skill_definition,
            adapter_config=adapter_config,
            skill_path=target_dir,
        )

    def create_skill(
        self,
        *,
        platform: str,
        category: str,
        description: str,
        adapter_spec: Optional[Dict[str, Any]] = None,
        name: Optional[str] = None,
        status: SkillStatus = SkillStatus.ACTIVE,
    ) -> SkillBundle:
        bundle = self.build_skill_bundle(
            platform=platform,
            category=category,
            description=description,
            adapter_spec=adapter_spec,
            name=name,
            status=status,
        )
        target_dir = bundle.skill_path
        if target_dir is None:
            raise ToolError("Skill bundle missing path")
        if target_dir.exists():
            raise ToolError(f"Skill already exists: {bundle.manifest.skill_id}")
        self._persist_bundle(bundle)
        return bundle

    def _persist_bundle(self, bundle: SkillBundle) -> None:
        target_dir = bundle.skill_path
        if target_dir is None:
            raise ToolError("Skill bundle missing path")
        target_dir.mkdir(parents=True, exist_ok=False)
        (target_dir / "SKILL.md").write_text(bundle.skill_markdown, encoding="utf-8")
        (target_dir / "skill.json").write_text(
            json.dumps(bundle.skill_definition, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (target_dir / "manifest.json").write_text(
            bundle.manifest.model_dump_json(indent=2),
            encoding="utf-8",
        )
        (target_dir / "adapter_config.json").write_text(
            json.dumps(bundle.adapter_config, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _render_skill_markdown(self, manifest: SkillManifest, skill_definition: Dict[str, Any]) -> str:
        return (
            "---\n"
            f'name: "{manifest.name}"\n'
            f'description: "{manifest.description}"\n'
            "---\n\n"
            f"# {manifest.name}\n\n"
            f"- skill_id: `{manifest.skill_id}`\n"
            f"- platform: `{manifest.platform}`\n"
            f"- category: `{manifest.category}`\n"
            f"- output_schema: `{manifest.output_schema}`\n\n"
            "```json\n"
            f"{json.dumps(skill_definition, ensure_ascii=False, indent=2)}\n"
            "```\n"
        )


skill_factory = SkillFactory()
