from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List

from shared.utils.exceptions import ToolError
from shared.config.backend_config import PROJECT_ROOT

from modules.data_ingest.core.models import Category, Platform
from modules.skill_lifecycle.skill_registry.models import (
    SkillBundle,
    SkillManifest,
    SkillStatus,
    utc_now_iso,
)
from modules.skill_lifecycle.skill_registry.parser import parse_skill_markdown


REPO_ROOT = PROJECT_ROOT
SKILLS_ROOT = REPO_ROOT / "skills"
DEFAULT_SKILLS_ROOT = SKILLS_ROOT / "default"
USER_SKILLS_ROOT = SKILLS_ROOT / "user"
LEGACY_SKILLS_ROOT = PROJECT_ROOT / "backend" / "skills"


class LocalSkillLibrary:
    def __init__(
        self,
        root: Optional[Path] = None,
        default_root: Optional[Path] = None,
    ) -> None:
        self.root = root or USER_SKILLS_ROOT
        self.default_root = default_root or DEFAULT_SKILLS_ROOT
        self.root.mkdir(parents=True, exist_ok=True)

    def list_manifests(
        self,
        platform: Optional[str] = None,
        category: Optional[str] = None,
        workflow_compatible: Optional[bool] = None,
    ) -> List[SkillManifest]:
        manifests: List[SkillManifest] = []
        candidate_roots = [self.root]
        if self.default_root.exists() and self.default_root != self.root:
            candidate_roots.append(self.default_root)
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

    def register_bundle(
        self,
        bundle: SkillBundle,
        *,
        source_type: str,
        source_ref: str,
        installed_by: str,
        allow_overwrite: bool = True,
    ) -> SkillManifest:
        manifest = bundle.manifest.model_copy(deep=True)
        now = utc_now_iso()
        target_dir = self.root / manifest.skill_id

        manifest.status = SkillStatus.ACTIVE
        manifest.workflow_compatible = True
        manifest.source_type = source_type
        manifest.source_ref = source_ref
        manifest.installed_at = now
        manifest.installed_by = installed_by
        manifest.updated_at = now
        if not manifest.created_at:
            manifest.created_at = now
        manifest.skill_dir = str(target_dir)

        if manifest.output_schema != "DataResult@v1":
            raise ToolError(
                f"Skill output_schema must be DataResult@v1, got {manifest.output_schema!r}"
            )
        if manifest.platform not in {item.value for item in Platform}:
            raise ToolError(f"Unsupported skill platform={manifest.platform}")
        if manifest.category not in {item.value for item in Category}:
            raise ToolError(f"Unsupported skill category={manifest.category}")

        if target_dir.exists() and not allow_overwrite:
            raise ToolError(f"Skill already exists: {manifest.skill_id}")
        if target_dir.exists():
            shutil.rmtree(target_dir)
        target_dir.mkdir(parents=True, exist_ok=False)
        (target_dir / "SKILL.md").write_text(bundle.skill_markdown, encoding="utf-8")
        (target_dir / "skill.json").write_text(
            json.dumps(bundle.skill_definition, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        (target_dir / "manifest.json").write_text(
            manifest.model_dump_json(indent=2),
            encoding="utf-8",
        )
        (target_dir / "adapter_config.json").write_text(
            json.dumps(bundle.adapter_config, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return manifest

    def register(
        self,
        bundle: SkillBundle,
        *,
        source_type: str,
        source_ref: str,
        installed_by: str,
        allow_overwrite: bool = True,
    ) -> SkillManifest:
        return self.register_bundle(
            bundle,
            source_type=source_type,
            source_ref=source_ref,
            installed_by=installed_by,
            allow_overwrite=allow_overwrite,
        )

    def import_skill_from_path(
        self,
        path: str | Path,
        *,
        platform: str,
        category: str,
        source_type: str,
        source_ref: str,
        installed_by: str = "auto_resolver",
    ) -> SkillManifest:
        from modules.skill_lifecycle.skill_registry.parser import parse_skill_markdown

        skill_root = Path(path)
        if skill_root.is_file():
            skill_root = skill_root.parent

        skill_md_path = skill_root / "SKILL.md"
        if not skill_md_path.exists():
            alt = skill_root / "skill.md"
            if alt.exists():
                skill_md_path = alt
        if not skill_md_path.exists():
            raise ToolError(f"Missing SKILL.md under {skill_root}")

        skill_markdown = skill_md_path.read_text(encoding="utf-8")
        parsed = parse_skill_markdown(skill_markdown)
        if not parsed.steps:
            raise ToolError(f"Skill markdown under {skill_root} has no executable steps")

        skill_json_path = skill_root / "skill.json"
        manifest_path = skill_root / "manifest.json"
        adapter_path = skill_root / "adapter_config.json"

        if skill_json_path.exists():
            skill_definition = json.loads(skill_json_path.read_text(encoding="utf-8"))
        else:
            skill_definition = {
                "name": parsed.name or skill_root.name,
                "description": parsed.description,
                "steps": [step.model_dump(mode="json") for step in parsed.steps],
                "parameters": {
                    item.name: {
                        "type": item.type,
                        "description": item.description,
                        **({"default": item.default_value} if item.default_value is not None else {}),
                    }
                    for item in parsed.parameters
                },
            }

        adapter_config: Dict[str, Any] = {}
        if adapter_path.exists():
            adapter_config = json.loads(adapter_path.read_text(encoding="utf-8"))
        inferred_adapter = adapter_config.get("adapter_name") or (
            "command" if parsed.fallback_cli or any(step.tool == "command_execute" for step in parsed.steps) else "mock"
        )

        if manifest_path.exists():
            manifest_payload = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_payload["platform"] = platform
            manifest_payload["category"] = category
            manifest_payload["workflow_compatible"] = True
            manifest_payload["status"] = SkillStatus.ACTIVE.value
            manifest_payload["output_schema"] = "DataResult@v1"
            manifest_payload["skill_dir"] = str(self.root / manifest_payload["skill_id"])
            manifest = SkillManifest(**manifest_payload)
        else:
            skill_id = self._skill_id_from_source(platform, category, parsed.name or skill_root.name)
            now = utc_now_iso()
            manifest = SkillManifest(
                skill_id=skill_id,
                name=parsed.name or skill_root.name,
                platform=platform,
                category=category,
                created_at=now,
                updated_at=now,
                status=SkillStatus.ACTIVE,
                entrypoint="skill.json",
                output_schema="DataResult@v1",
                input_schema=skill_definition.get("parameters") or {},
                workflow_compatible=True,
                description=parsed.description,
                adapter_name=inferred_adapter,
                skill_dir=str(self.root / skill_id),
            )
        if manifest.adapter_name == "mock" and inferred_adapter == "command":
            manifest.adapter_name = "command"

        bundle = SkillBundle(
            manifest=manifest,
            skill_markdown=skill_markdown,
            skill_definition=skill_definition,
            adapter_config=adapter_config,
            skill_path=self.root / manifest.skill_id,
        )
        return self.register_bundle(
            bundle,
            source_type=source_type,
            source_ref=source_ref,
            installed_by=installed_by,
        )

    async def install_remote_skill(
        self,
        *,
        platform: str,
        category: str,
        source_type: str,
        source_ref: str,
        installed_by: str = "auto_resolver",
        candidate_name: str = "",
        candidate_description: str = "",
        need_terms: list[str] | None = None,
    ) -> SkillManifest:
        if source_type == "skillsmp":
            from modules.skill_lifecycle.providers.skillsmp_client import install_skill_zip

            payload = await install_skill_zip(source=source_ref)
            skills = payload.get("skills", [])
            ranked_skills = self._rank_remote_skill_items(
                skills,
                source_ref=source_ref,
                candidate_name=candidate_name,
                candidate_description=candidate_description,
                need_terms=need_terms or [platform, category],
            )
            if not ranked_skills:
                raise ToolError(
                    "installed_skill_mismatch: no SkillsMP child skill matched "
                    f"source={source_ref}"
                )
            last_error = ""
            for _, item in ranked_skills:
                skill_dir = item.get("skillDir")
                if not skill_dir:
                    continue
                try:
                    return self.import_skill_from_path(
                        skill_dir,
                        platform=platform,
                        category=category,
                        source_type=source_type,
                        source_ref=source_ref,
                        installed_by=installed_by,
                    )
                except Exception as exc:
                    last_error = str(exc)
                    continue
            raise ToolError(
                "installed_skill_mismatch: unable to import a matched executable "
                f"skill from SkillsMP source={source_ref}: {last_error}"
            )

        if source_type == "github":
            from modules.skill_lifecycle.providers.skillsmp_client import load_skill_md_from_github

            markdown = load_skill_md_from_github(source_ref)
            import_root = PROJECT_ROOT / "workspace" / "remote_skill_imports"
            import_root.mkdir(parents=True, exist_ok=True)
            temp_dir = import_root / self._skill_id_from_source(platform, category, source_ref)
            if temp_dir.exists():
                shutil.rmtree(temp_dir)
            temp_dir.mkdir(parents=True, exist_ok=False)
            (temp_dir / "SKILL.md").write_text(markdown, encoding="utf-8")
            return self.import_skill_from_path(
                temp_dir,
                platform=platform,
                category=category,
                source_type=source_type,
                source_ref=source_ref,
                installed_by=installed_by,
            )

        raise ToolError(f"Unsupported remote source_type={source_type}")

    @staticmethod
    def _preferred_skill_names_from_source(source_ref: str) -> set[str]:
        ref = (source_ref or "").strip().rstrip("/")
        if not ref:
            return set()
        parts = [part for part in re.split(r"[/#?]+", ref.lower()) if part]
        preferred = {parts[-1]} if parts else set()
        if "skills" in parts:
            idx = len(parts) - 1 - parts[::-1].index("skills")
            if idx + 1 < len(parts):
                preferred.add(parts[idx + 1])
        return {LocalSkillLibrary._normalize_match_text(name) for name in preferred if name}

    @staticmethod
    def _source_ref_has_concrete_child_path(source_ref: str) -> bool:
        parts = [part for part in re.split(r"[/#?]+", (source_ref or "").lower()) if part]
        if "tree" not in parts:
            return False
        tree_idx = parts.index("tree")
        return len(parts) > tree_idx + 2

    @classmethod
    def _matches_source_ref_child(
        cls,
        *,
        source_ref: str,
        skill_dir: str,
        item_name: str,
        parsed_name: str,
    ) -> bool:
        preferred_names = cls._preferred_skill_names_from_source(source_ref)
        if not cls._source_ref_has_concrete_child_path(source_ref) or not preferred_names:
            return True
        skill_path_parts = {
            cls._normalize_match_text(part)
            for part in Path(skill_dir).parts
            if part and part not in {"/", "."}
        }
        names = {
            cls._normalize_match_text(item_name),
            cls._normalize_match_text(Path(skill_dir).name),
            cls._normalize_match_text(parsed_name),
            *skill_path_parts,
        }
        for preferred in preferred_names:
            if not preferred:
                continue
            if preferred in names:
                return True
        return False

    @classmethod
    def _rank_remote_skill_items(
        cls,
        skills: list[dict],
        *,
        source_ref: str,
        candidate_name: str = "",
        candidate_description: str = "",
        need_terms: list[str] | None = None,
    ) -> list[tuple[int, dict]]:
        preferred_names = cls._preferred_skill_names_from_source(source_ref)
        terms = cls._tokenize_match_text(
            " ".join([candidate_name, candidate_description, *(need_terms or [])])
        )
        ranked: list[tuple[int, dict]] = []
        for item in skills:
            if not isinstance(item, dict):
                continue
            skill_dir = str(item.get("skillDir") or "")
            item_name = str(item.get("name") or "")
            parsed_name = ""
            parsed_description = ""
            try:
                markdown = (Path(skill_dir) / "SKILL.md").read_text(encoding="utf-8")
                parsed = parse_skill_markdown(markdown)
                parsed_name = parsed.name or ""
                parsed_description = parsed.description or ""
                command_text = " ".join(
                    [
                        step.tool
                        + " "
                        + json.dumps(step.args, ensure_ascii=False, sort_keys=True)
                        for step in parsed.steps
                    ]
                )
            except Exception:
                markdown = ""
                command_text = ""
            child_name = Path(skill_dir).name
            if not cls._matches_source_ref_child(
                source_ref=source_ref,
                skill_dir=skill_dir,
                item_name=item_name,
                parsed_name=parsed_name,
            ):
                continue
            haystack = cls._normalize_match_text(
                " ".join(
                    [
                        item_name,
                        child_name,
                        parsed_name,
                        parsed_description,
                        command_text,
                        markdown[:500],
                    ]
                )
            )
            score = 0
            names = {
                cls._normalize_match_text(item_name),
                cls._normalize_match_text(child_name),
                cls._normalize_match_text(parsed_name),
            }
            if names & preferred_names:
                score += 10
            for preferred in preferred_names:
                if preferred and preferred in haystack:
                    score += 6
            for term in terms:
                if term in haystack:
                    score += 2
            if candidate_name and cls._normalize_match_text(candidate_name) in haystack:
                score += 4
            if candidate_description and any(
                term in haystack
                for term in cls._tokenize_match_text(candidate_description)
            ):
                score += 2
            if score > 0:
                ranked.append((score, item))
        ranked.sort(key=lambda pair: (-pair[0], str(pair[1].get("name") or "")))
        return ranked

    @staticmethod
    def _normalize_match_text(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")

    @classmethod
    def _tokenize_match_text(cls, value: str) -> set[str]:
        normalized = cls._normalize_match_text(value)
        tokens = {token for token in normalized.split("-") if len(token) >= 3}
        if normalized:
            tokens.add(normalized)
        return tokens

    @staticmethod
    def _skill_id_from_source(platform: str, category: str, seed: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", (seed or "").lower()).strip("-")
        return f"{platform}_{category}_{slug or 'skill'}"


skill_library = LocalSkillLibrary()
