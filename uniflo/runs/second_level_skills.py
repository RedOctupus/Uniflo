"""Second-level Skill asset service."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any

from uniflo.data.paths import get_second_level_skills_dir
from uniflo.runs.models import RunRecord
from uniflo.runs.service import RunStore, utc_now


_SAFE_NAME = re.compile(r"[^A-Za-z0-9_. -]+")


def new_skill_id() -> str:
    return f"sls_{uuid.uuid4().hex[:12]}"


def _clean_text(value: str | None, fallback: str) -> str:
    text = (value or "").strip()
    if not text:
        return fallback
    return _SAFE_NAME.sub("", text)[:120].strip() or fallback


def _markdown_block(value: str | None) -> str:
    text = value or ""
    return text.replace("```", "'''")


class SecondLevelSkillService:
    """Create, list, read, and execute generated second-level Skills."""

    def __init__(self, root: Path | None = None, run_store: RunStore | None = None) -> None:
        self.root = root or get_second_level_skills_dir()
        self.run_store = run_store or RunStore()

    def create_from_run(
        self,
        *,
        run_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> dict[str, Any]:
        record = self.run_store.get(run_id)
        if record is None:
            raise KeyError(run_id)
        if record.status != "succeeded":
            raise ValueError("Second-level Skills can only be created from succeeded runs")
        return self._write_skill(record, name=name, description=description)

    def _write_skill(
        self,
        record: RunRecord,
        *,
        name: str | None,
        description: str | None,
    ) -> dict[str, Any]:
        skill_id = new_skill_id()
        skill_dir = self.root / skill_id
        skill_dir.mkdir(parents=True, exist_ok=False)

        display_name = _clean_text(name, f"Second-level Skill {skill_id}")
        summary = _clean_text(
            description,
            f"Generated from successful Run {record.id}.",
        )
        metadata = {
            "id": skill_id,
            "name": display_name,
            "description": summary,
            "source_run_id": record.id,
            "created_at": utc_now(),
        }

        skill_md = self._render_skill_md(metadata, record)
        (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")
        (skill_dir / "metadata.json").write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return metadata

    def _render_skill_md(self, metadata: dict[str, Any], record: RunRecord) -> str:
        return (
            "---\n"
            f"name: {metadata['id']}\n"
            f"description: {json.dumps(metadata['description'], ensure_ascii=False)}\n"
            "---\n\n"
            f"# {metadata['name']}\n\n"
            "This second-level Skill was generated from a successful Uniflo Run. "
            "Use it as reusable context for similar future requests.\n\n"
            "## Source Request\n\n"
            "```text\n"
            f"{_markdown_block(record.input)}\n"
            "```\n\n"
            "## Successful Output\n\n"
            "```text\n"
            f"{_markdown_block(record.output)}\n"
            "```\n"
        )

    def list(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        if not self.root.exists():
            return items
        for metadata_path in self.root.glob("*/metadata.json"):
            try:
                data = json.loads(metadata_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(data, dict):
                items.append(data)
        return sorted(items, key=lambda item: str(item.get("created_at", "")), reverse=True)

    def get(self, skill_id: str) -> dict[str, Any] | None:
        skill_dir = self.root / skill_id
        metadata_path = skill_dir / "metadata.json"
        skill_path = skill_dir / "SKILL.md"
        if not metadata_path.exists() or not skill_path.exists():
            return None
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        return {"metadata": metadata, "content": skill_path.read_text(encoding="utf-8")}

    def get_content(self, skill_id: str) -> str | None:
        payload = self.get(skill_id)
        if payload is None:
            return None
        return str(payload["content"])
