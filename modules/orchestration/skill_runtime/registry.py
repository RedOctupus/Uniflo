"""
Map logical tool names used in Skill JSON to real OpenManus BaseTool.name entries.
"""

from __future__ import annotations

from typing import Any, Dict

from shared.utils.exceptions import ToolError
from shared.utils.logger import logger
from modules.orchestration.runtime.tools.base import BaseTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection

_ALIASES: Dict[str, str] = {
    "shell": "command_execute",
    "bash": "command_execute",
    "sh": "command_execute",
    "cmd": "command_execute",
    "powershell": "command_execute",
    "py": "python_execute",
    "python": "python_execute",
    "run_python": "python_execute",
    "code": "python_execute",
}


class SkillToolRegistry:
    def __init__(self, collection: ToolCollection):
        self._collection = collection

    def resolve_name(self, logical: str) -> str:
        key = (logical or "").strip()
        if not key:
            raise ToolError("Empty tool name in skill step")
        low = key.lower()
        return _ALIASES.get(low, key)

    def has_tool(self, logical: str) -> bool:
        return self.resolve_name(logical) in self._collection.tool_map

    async def invoke(self, logical_name: str, args: Dict[str, Any]) -> Any:
        resolved = self.resolve_name(logical_name)
        tool: BaseTool | None = self._collection.tool_map.get(resolved)
        if tool is None:
            known = sorted(self._collection.tool_map.keys())
            raise ToolError(
                f"Tool '{logical_name}' → '{resolved}' not in registry. Known tools: {known}"
            )
        if resolved == "terminate":
            raise ToolError("Skill plans must not invoke 'terminate' directly")

        logger.info(f"skill.registry: invoking tool={resolved} (from logical={logical_name})")
        return await tool.execute(**args)
