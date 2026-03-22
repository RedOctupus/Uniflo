"""
Expose the Skill execution engine as an OpenManus tool (`skill_engine_execute`).

Binds to the same :class:`ToolCollection` as Manus so skill steps call real tools.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from app.exceptions import ToolError
from app.skill.engine import SkillExecutionEngine
from app.skill.parser import parse_skill_markdown
from app.skill.registry import SkillToolRegistry
from app.tool.base import BaseTool, ToolResult
from app.tool.skillsmp_tool import _fetch_github_raw_text, _parse_github_tree_url
from app.tool.tool_collection import ToolCollection


def _load_skill_md_from_github(github_url: str) -> str:
    """Fetch SKILL.md from a GitHub tree URL (same layout as SkillsMP skills)."""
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
    """
    Parse SKILL.md (markdown + optional JSON plan), then run steps via the tool registry.

    **Machine-readable plan (recommended):** add a fenced block::

        ```json
        {
          "parameters": {
            "input_file": { "type": "string", "description": "Path under workspace" }
          },
          "steps": [
            { "id": "1", "tool": "python_execute", "args": { "code": "print('ok')" } }
          ]
        }
        ```

    **Fallback:** if ``steps`` is absent, bash lines inside ```bash``` fences become
    ``command_execute`` steps (``allow_unsafe: true``).
    """

    name: str = "skill_engine_execute"
    description: str = (
        "Parse a Skill from SKILL.md (provide markdown text or a GitHub tree URL), "
        "optionally substitute {{param}} placeholders from inputs, then execute "
        "registered tools in order. Results are saved under workspace/skill_runs/<id>/report.json."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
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
        """Called from Manus.create() so invocations use the live agent tool set."""
        self._collection = collection

    def _require_collection(self) -> ToolCollection:
        if self._collection is None:
            raise ToolError(
                "Skill engine not bound to tools yet (internal: bind_tool_collection)"
            )
        return self._collection

    async def execute(
        self,
        github_url: str = "",
        skill_markdown: str = "",
        inputs: Optional[Dict[str, Any]] = None,
        parse_only: bool = False,
        run_id: str = "",
        **kwargs: Any,
    ) -> ToolResult:
        md = (skill_markdown or "").strip()
        gu = (github_url or "").strip()
        if not md and not gu:
            raise ToolError("Provide either skill_markdown or github_url")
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
    """Lightweight helper: return ParsedSkill JSON without executing."""

    name: str = "skill_engine_parse"
    description: str = (
        "Parse SKILL.md only (github_url or skill_markdown) and return structured steps/parameters."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "github_url": {"type": "string"},
            "skill_markdown": {"type": "string"},
        },
    }

    async def execute(
        self,
        github_url: str = "",
        skill_markdown: str = "",
        **kwargs: Any,
    ) -> ToolResult:
        md = (skill_markdown or "").strip()
        gu = (github_url or "").strip()
        if not md and not gu:
            raise ToolError("Provide either skill_markdown or github_url")
        if not md and gu:
            md = _load_skill_md_from_github(gu)
        parsed = parse_skill_markdown(md)
        return ToolResult(output=parsed.model_dump_json(indent=2))
