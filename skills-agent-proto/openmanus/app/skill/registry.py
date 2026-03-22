"""
Map logical tool names used in Skill JSON to real OpenManus BaseTool.name entries.

Extend ALIASES when you add skills that use synonyms (shell/bash → command_execute).
"""

from __future__ import annotations

from typing import Any, Dict

from app.exceptions import ToolError
from app.logger import logger
from app.tool.base import BaseTool
from app.tool.tool_collection import ToolCollection

# Logical name (from SKILL JSON) -> actual registered tool name on Manus.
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
    """Resolves and invokes tools from the same ToolCollection Manus uses."""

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
        """
        Call ``BaseTool.execute`` with substituted args.

        Returns whatever the tool returns (ToolResult or legacy dict for python_execute).
        """
        resolved = self.resolve_name(logical_name)
        tool: BaseTool | None = self._collection.tool_map.get(resolved)
        if tool is None:
            known = sorted(self._collection.tool_map.keys())
            raise ToolError(
                f"Tool '{logical_name}' → '{resolved}' not in registry. "
                f"Known tools: {known}"
            )
        if resolved == "terminate":
            raise ToolError("Skill plans must not invoke 'terminate' directly")

        logger.info(f"skill.registry: invoking tool={resolved} (from logical={logical_name})")
        # BaseTool.execute is async
        return await tool.execute(**args)
