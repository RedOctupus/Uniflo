"""Second-level Skill asset service."""

from __future__ import annotations

import json
import re
import shutil
import uuid
from pathlib import Path
from typing import Any

from uniflo.data.paths import get_second_level_skills_dir
from uniflo.runs.models import RunRecord
from uniflo.runs.service import RunStore, utc_now

_MISSING = object()


_SAFE_NAME = re.compile(r"[^A-Za-z0-9_. -]+")
_SKILL_ID_RE = re.compile(r"^sls_[0-9a-f]{12}$")
_SKILL_FM = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n?(.*)\Z", re.DOTALL)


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


def _split_skill_markdown(text: str) -> tuple[str, str]:
    """Return ``(frontmatter_block, body)``;若无闭合 frontmatter 则 body 为全文。"""
    raw = text.lstrip("\ufeff")
    m = _SKILL_FM.match(raw)
    if not m:
        return "", raw
    return m.group(1).strip(), m.group(2).lstrip("\n")


def _compose_skill_md(*, title: str, description: str, body: str) -> str:
    body_stripped = body.rstrip() + ("\n" if body.rstrip() else "\n")
    return (
        "---\n"
        f"name: {json.dumps(title, ensure_ascii=False)}\n"
        f"description: {json.dumps(description, ensure_ascii=False)}\n"
        "---\n\n"
        f"{body_stripped}"
    )


class SecondLevelSkillService:
    """Create, list, read, and execute generated second-level Skills."""

    def __init__(self, root: Path | None = None, run_store: RunStore | None = None) -> None:
        self.root = root or get_second_level_skills_dir()
        self.run_store = run_store or RunStore()

    def _assert_skill_id(self, skill_id: str) -> str:
        sid = str(skill_id or "").strip()
        if not _SKILL_ID_RE.fullmatch(sid):
            raise ValueError("Invalid second-level skill id")
        return sid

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

    def create_manual(
        self,
        *,
        name: str,
        description: str | None = None,
        content: str | None = None,
    ) -> dict[str, Any]:
        """在工作区新建二级技能目录（不依赖 Run）。"""
        skill_id = new_skill_id()
        skill_dir = self.root / skill_id
        skill_dir.mkdir(parents=True, exist_ok=False)

        display_name = _clean_text(name, skill_id)
        summary = _clean_text(description or "", "User-created second-level skill.")
        now = utc_now()
        metadata: dict[str, Any] = {
            "id": skill_id,
            "name": display_name,
            "description": summary,
            "created_at": now,
            "updated_at": now,
        }
        body = (content or "").strip()
        if not body:
            body = f"# {display_name}\n\n{summary}\n"
        skill_md = _compose_skill_md(title=display_name, description=summary, body=body)
        (skill_dir / "SKILL.md").write_text(skill_md, encoding="utf-8")
        (skill_dir / "metadata.json").write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return metadata

    def update(
        self,
        skill_id: str,
        *,
        name: Any = _MISSING,
        description: Any = _MISSING,
        content: Any = _MISSING,
    ) -> dict[str, Any]:
        """更新 ``metadata.json`` 与 ``SKILL.md``。未传入的字段保持不变。"""
        sid = self._assert_skill_id(skill_id)
        payload = self.get(sid)
        if payload is None:
            raise KeyError(sid)
        if name is _MISSING and description is _MISSING and content is _MISSING:
            raise ValueError("At least one of name, description, content is required")

        meta = dict(payload["metadata"])
        old_md = str(payload["content"])

        if name is not _MISSING:
            if not isinstance(name, str):
                raise TypeError("name must be str")
            meta["name"] = _clean_text(name, str(meta.get("name") or sid))
        if description is not _MISSING:
            if description is None:
                meta["description"] = ""
            elif isinstance(description, str):
                meta["description"] = _clean_text(description, str(meta.get("description") or ""))
            else:
                raise TypeError("description must be str or null")

        if content is not _MISSING:
            if not isinstance(content, str):
                raise TypeError("content must be str")
            new_md = content
        else:
            _, body = _split_skill_markdown(old_md)
            new_md = _compose_skill_md(
                title=str(meta.get("name") or sid),
                description=str(meta.get("description") or ""),
                body=body,
            )

        meta["updated_at"] = utc_now()
        skill_dir = self.root / sid
        (skill_dir / "metadata.json").write_text(
            json.dumps(meta, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        (skill_dir / "SKILL.md").write_text(new_md, encoding="utf-8")
        return meta

    def delete(self, skill_id: str) -> None:
        sid = self._assert_skill_id(skill_id)
        d = self.root / sid
        if not d.is_dir():
            raise KeyError(sid)
        shutil.rmtree(d)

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
                sid = str(data.get("id") or "")
                if _SKILL_ID_RE.fullmatch(sid):
                    items.append(data)

        def _sort_key(item: dict[str, Any]) -> str:
            return str(item.get("updated_at") or item.get("created_at") or "")

        return sorted(items, key=_sort_key, reverse=True)

    def get(self, skill_id: str) -> dict[str, Any] | None:
        try:
            sid = self._assert_skill_id(skill_id)
        except ValueError:
            return None
        skill_dir = self.root / sid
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
