"""
Expose the Skill execution engine as tools under the orchestration skill runtime.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from modules.skill_lifecycle.providers.skillsmp_client import load_skill_md_from_github
from modules.skill_lifecycle.skill_registry.registry import skill_library
from modules.skill_lifecycle.skill_registry.parser import parse_skill_markdown
from modules.orchestration.runtime.tools.base import BaseTool, ToolResult
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.engine import SkillExecutionEngine
from modules.orchestration.skill_runtime.registry import SkillToolRegistry
from shared.utils.exceptions import ToolError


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
                "description": "Local skill id under repository skills/user or skills/default.",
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
        from shared.schemas.errors import ErrorCodes

        md = (skill_markdown or "").strip()
        sid = (skill_id or "").strip()
        gu = (github_url or "").strip()
        if not md and not gu and not sid:
            res = self.fail_response(
                "Provide one of skill_id, skill_markdown, or github_url"
            )
            res.error_code = ErrorCodes.INVALID_ARGUMENTS
            res.status = "failed"
            return res
        if sid:
            bundle = skill_library.load_bundle(sid)
            md = bundle.skill_markdown
        if not md and gu:
            md = load_skill_md_from_github(gu)

        parsed = parse_skill_markdown(md)
        if parse_only:
            res = self.success_response(
                {
                    "parsed": parsed.model_dump(),
                    "note": "parse_only=true: steps not executed",
                }
            )
            res.status = "completed"
            return res

        if not parsed.steps:
            res = self.success_response(
                {
                    "warning": "No steps to run (add JSON steps or bash fences to SKILL.md)",
                    "parsed_preview": {
                        "name": parsed.name,
                        "description": parsed.description,
                        "fallback_cli": parsed.fallback_cli,
                    },
                }
            )
            res.status = "completed"
            return res

        coll = self._require_collection()
        registry = SkillToolRegistry(coll)
        engine = SkillExecutionEngine(registry)
        report = await engine.run(parsed, inputs=inputs or {}, run_id=run_id or None)
        if not report.success:
            res = self.fail_response(
                msg=report.model_dump_json(indent=2),
                summary=report.summary or "Skill execution failed",
            )
            res.status = "failed"
            return res
        res = self.success_response(report.model_dump(mode="json"))
        res.status = "completed"
        return res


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
        from shared.schemas.errors import ErrorCodes

        md = (skill_markdown or "").strip()
        sid = (skill_id or "").strip()
        gu = (github_url or "").strip()
        if not md and not gu and not sid:
            res = self.fail_response(
                "Provide one of skill_id, skill_markdown, or github_url"
            )
            res.error_code = ErrorCodes.INVALID_ARGUMENTS
            res.status = "failed"
            return res
        if sid:
            md = skill_library.load_bundle(sid).skill_markdown
        if not md and gu:
            md = load_skill_md_from_github(gu)
        parsed = parse_skill_markdown(md)
        res = self.success_response(parsed.model_dump_json(indent=2))
        res.status = "completed"
        return res


__all__ = ["SkillEngineExecuteTool", "SkillEngineParseTool"]
