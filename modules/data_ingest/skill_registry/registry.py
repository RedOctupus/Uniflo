from __future__ import annotations

import json
from pathlib import Path
from typing import List

from shared.utils.exceptions import ToolError
from shared.config.backend_config import PROJECT_ROOT

from modules.data_ingest.skill_registry.models import SkillBundle, SkillManifest


REPO_ROOT = PROJECT_ROOT
SKILLS_ROOT = REPO_ROOT / "skills"
LEGACY_SKILLS_ROOT = PROJECT_ROOT / "backend" / "skills"


class LocalSkillLibrary:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or SKILLS_ROOT
        self.root.mkdir(parents=True, exist_ok=True)

    def list_manifests(
        self,
        platform: str | None = None,
        category: str | None = None,
        workflow_compatible: bool | None = None,
    ) -> List[SkillManifest]:
        manifests: List[SkillManifest] = []
        candidate_roots = [self.root]
        if self.root != LEGACY_SKILLS_ROOT and LEGACY_SKILLS_ROOT.exists():
            candidate_roots.append(LEGACY_SKILLS_ROOT)

        seen: set[str] = set()
        for candidate_root in candidate_roots:
            for manifest_path in sorted(candidate_root.glob("*/manifest.json")):
                payload = json.loads(manifest_path.read_text(encoding="utf-8"))
                payload["skill_dir"] = str(manifest_path.parent)
                manifest = SkillManifest(**payload)
                if manifest.skill_id in seen:
                    continue
                if platform and manifest.platform != platform:
                    continue
                if category and manifest.category != category:
                    continue
                if workflow_compatible is not None and manifest.workflow_compatible != workflow_compatible:
                    continue
                manifests.append(manifest)
                seen.add(manifest.skill_id)
        return manifests

    def get_manifest(self, skill_id: str) -> SkillManifest:
        for manifest in self.list_manifests():
            if manifest.skill_id == skill_id:
                return manifest
        raise ToolError(f"Unknown skill_id={skill_id}")

    def load_bundle(self, skill_id: str) -> SkillBundle:
        manifest = self.get_manifest(skill_id)
        skill_dir = Path(manifest.skill_dir or self.root / skill_id)
        skill_md_path = skill_dir / "SKILL.md"
        skill_json_path = skill_dir / "skill.json"
        adapter_path = skill_dir / "adapter_config.json"
        if not skill_md_path.exists() or not skill_json_path.exists():
            raise ToolError(f"Incomplete skill bundle for skill_id={skill_id}")
        adapter_config = {}
        if adapter_path.exists():
            adapter_config = json.loads(adapter_path.read_text(encoding="utf-8"))
        return SkillBundle(
            manifest=manifest,
            skill_markdown=skill_md_path.read_text(encoding="utf-8"),
            skill_definition=json.loads(skill_json_path.read_text(encoding="utf-8")),
            adapter_config=adapter_config,
            skill_path=skill_dir,
        )


skill_library = LocalSkillLibrary()
