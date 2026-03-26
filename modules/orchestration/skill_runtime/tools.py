"""
Expose the Skill execution engine as tools under the orchestration skill runtime.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from modules.data_ingest.skill_registry import skill_library
from modules.orchestration.runtime.tools.base import BaseTool, ToolResult
from modules.orchestration.runtime.tools.skillsmp import (
    _fetch_github_raw_text,
    _parse_github_tree_url,
)
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime import (
    SkillExecutionEngine,
    SkillToolRegistry,
    parse_skill_markdown,
)
from shared.utils.exceptions import ToolError


def _load_skill_md_from_github(github_url: str) -> str:
    owner, repo, branch, path = _parse_github_tree_url(github_url)
    raw_base = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
    for fn in ("SKILL.md", "skill.md"):
        url = f"{raw_base}/{fn}"
        try:
            return _fetch_github_raw_text(url)
        except ToolError:
            continue
    raise ToolError(f"Could not fetch SKILL.md from githubUrl={github_url}")


class SkillEngineExecuteTool(BaseTool):
    name: str = "skill_engine_execute"
    description: str = (
        "Parse a Skill from SKILL.md (provide markdown text or a GitHub tree URL), "
        "optionally substitute {{param}} placeholders from inputs, then execute "
        "registered tools in order. Results are saved under workspace/skill_runs/<id>/report.json."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "skill_id": {
                "type": "string",
                "description": "Local skill id under repository skills/.",
            },
            "github_url": {
                "type": "string",
                "description": "GitHub tree URL to the skill folder (SkillsMP githubUrl).",
            },
            "skill_markdown": {
                "type": "string",
                "description": "Raw SKILL.md text if not using github_url.",
            },
            "inputs": {
                "type": "object",
                "description": "Values for {{param}} substitution in step args.",
            },
            "parse_only": {
                "type": "boolean",
                "description": "If true, only parse and return the plan without running.",
                "default": False,
            },
            "run_id": {
                "type": "string",
                "description": "Optional run id folder name under workspace/skill_runs/.",
            },
        },
    }

    _collection: Optional[ToolCollection] = None

    def bind_tool_collection(self, collection: ToolCollection) -> None:
        self._collection = collection

    def _require_collection(self) -> ToolCollection:
        if self._collection is None:
            raise ToolError(
                "Skill engine not bound to tools yet (internal: bind_tool_collection)"
            )
        return self._collection

    async def execute(
        self,
        skill_id: str = "",
        github_url: str = "",
        skill_markdown: str = "",
        inputs: Optional[Dict[str, Any]] = None,
        parse_only: bool = False,
        run_id: str = "",
        **kwargs: Any,
    ) -> ToolResult:
        md = (skill_markdown or "").strip()
        sid = (skill_id or "").strip()
        gu = (github_url or "").strip()
        if not md and not gu and not sid:
            raise ToolError("Provide one of skill_id, skill_markdown, or github_url")
        if sid:
            bundle = skill_library.load_bundle(sid)
            md = bundle.skill_markdown
        if not md and gu:
            md = _load_skill_md_from_github(gu)

        parsed = parse_skill_markdown(md)
        if parse_only:
            return self.success_response(
                {
                    "parsed": parsed.model_dump(),
                    "note": "parse_only=true: steps not executed",
                }
            )

        if not parsed.steps:
            return self.success_response(
                {
                    "warning": "No steps to run (add JSON steps or bash fences to SKILL.md)",
                    "parsed_preview": {
                        "name": parsed.name,
                        "description": parsed.description,
                        "fallback_cli": parsed.fallback_cli,
                    },
                }
            )

        coll = self._require_collection()
        registry = SkillToolRegistry(coll)
        engine = SkillExecutionEngine(registry)
        report = await engine.run(parsed, inputs=inputs or {}, run_id=run_id or None)
        return self.success_response(report.model_dump(mode="json"))


class SkillEngineParseTool(BaseTool):
    name: str = "skill_engine_parse"
    description: str = (
        "Parse SKILL.md only (github_url or skill_markdown) and return structured steps/parameters."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "skill_id": {"type": "string"},
            "github_url": {"type": "string"},
            "skill_markdown": {"type": "string"},
        },
    }

    async def execute(
        self,
        skill_id: str = "",
        github_url: str = "",
        skill_markdown: str = "",
        **kwargs: Any,
    ) -> ToolResult:
        md = (skill_markdown or "").strip()
        sid = (skill_id or "").strip()
        gu = (github_url or "").strip()
        if not md and not gu and not sid:
            raise ToolError("Provide one of skill_id, skill_markdown, or github_url")
        if sid:
            md = skill_library.load_bundle(sid).skill_markdown
        if not md and gu:
            md = _load_skill_md_from_github(gu)
        parsed = parse_skill_markdown(md)
        return ToolResult(output=parsed.model_dump_json(indent=2))


__all__ = ["SkillEngineExecuteTool", "SkillEngineParseTool"]
