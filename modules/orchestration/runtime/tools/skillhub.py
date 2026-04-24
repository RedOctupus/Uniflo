import json
from typing import Any, Dict, Optional

from modules.skill_lifecycle.skill_registry.sources.skillhub import SkillHubSource
from modules.orchestration.runtime.tools.base import BaseTool, ToolResult


class SkillHubSearchTool(BaseTool):
    name: str = "skillhub_search"
    description: str = "Search for skills in the remote SkillHub registry."
    parameters: dict = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The search keyword."},
            "limit": {
                "type": "integer",
                "description": "Maximum number of results to return.",
                "default": 5,
            },
        },
        "required": ["query"],
    }

    async def execute(
        self,
        query: str,
        limit: int = 5,
        **kwargs: Any,
    ) -> ToolResult:
        source = SkillHubSource()
        res = await source.search(query=query, limit=limit)
        return self.success_response(res.model_dump(mode="json"))


class SkillHubInspectTool(BaseTool):
    name: str = "skillhub_inspect"
    description: str = "Get detailed information about a specific skill from SkillHub."
    parameters: dict = {
        "type": "object",
        "properties": {
            "source_ref": {
                "type": "string",
                "description": "The slug or source reference of the skill.",
            }
        },
        "required": ["source_ref"],
    }

    async def execute(
        self,
        source_ref: str,
        **kwargs: Any,
    ) -> ToolResult:
        source = SkillHubSource()
        res = await source.inspect(source_ref=source_ref)
        return self.success_response(res.model_dump(mode="json"))


class SkillHubInstallTool(BaseTool):
    name: str = "skillhub_install"
    description: str = "Install a skill from SkillHub to the local registry."
    parameters: dict = {
        "type": "object",
        "properties": {
            "source_ref": {
                "type": "string",
                "description": "The slug or source reference of the skill to install.",
            },
            "platform": {
                "type": "string",
                "description": "The platform category (e.g. weather, taobao, etc.).",
                "default": "weather",
            },
            "category": {
                "type": "string",
                "description": "The skill category (e.g. forecast, product, etc.).",
                "default": "forecast",
            },
        },
        "required": ["source_ref"],
    }

    async def execute(
        self,
        source_ref: str,
        platform: str = "weather",
        category: str = "forecast",
        **kwargs: Any,
    ) -> ToolResult:
        source = SkillHubSource()
        res = await source.install(
            source_ref=source_ref, platform=platform, category=category
        )
        return self.success_response(res.model_dump(mode="json"))


class SkillHubCheckEligibilityTool(BaseTool):
    name: str = "skillhub_check_eligibility"
    description: str = "Check if an installed SkillHub skill is runnable."
    parameters: dict = {
        "type": "object",
        "properties": {
            "source_ref": {
                "type": "string",
                "description": "The slug or source reference of the installed skill.",
            }
        },
        "required": ["source_ref"],
    }

    async def execute(
        self,
        source_ref: str,
        **kwargs: Any,
    ) -> ToolResult:
        source = SkillHubSource()
        res = await source.check_eligibility(source_ref=source_ref)
        return self.success_response(res.model_dump(mode="json"))


__all__ = [
    "SkillHubSearchTool",
    "SkillHubInspectTool",
    "SkillHubInstallTool",
    "SkillHubCheckEligibilityTool",
]
