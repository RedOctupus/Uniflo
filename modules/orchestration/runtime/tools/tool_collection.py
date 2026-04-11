from typing import Any, Dict, List

from modules.orchestration.runtime.tools.base import BaseTool, ToolFailure, ToolResult
from shared.utils.exceptions import ToolError
from shared.utils.logger import logger


class ToolCollection:
    class Config:
        arbitrary_types_allowed = True

    def __init__(self, *tools: BaseTool):
        self.tools = tools
        self.tool_map = {tool.name: tool for tool in tools}

    def __iter__(self):
        return iter(self.tools)

    def to_params(self) -> List[Dict[str, Any]]:
        return [tool.to_param() for tool in self.tools]

    async def execute(
        self, *, name: str, tool_input: Dict[str, Any] = None
    ) -> ToolResult:
        from shared.schemas.errors import ErrorCodes

        tool = self.tool_map.get(name)
        if not tool:
            return ToolFailure(
                error=f"Tool {name} is invalid",
                success=False,
                status="failed",
                error_code=ErrorCodes.INVALID_ARGUMENTS,
                error_summary=f"Tool {name} is invalid",
            )
        try:
            return await tool(**(tool_input or {}))
        except ToolError as e:
            return ToolFailure(
                error=e.message,
                success=False,
                status="failed",
                error_code=ErrorCodes.FETCH_ERROR,
                error_summary=e.message,
                debug_output=e.message,
            )
        except Exception as e:
            import traceback

            tb_str = traceback.format_exc()
            logger.error(f"Unexpected error executing tool {name}: {e}\n{tb_str}")
            return ToolFailure(
                error=str(e),
                success=False,
                status="failed",
                error_code=ErrorCodes.FETCH_ERROR,  # Using FETCH_ERROR as a general catch-all for now
                error_summary=f"执行 {name} 工具时遇到意外错误。",
                debug_output=tb_str,
            )

    async def execute_all(self) -> List[ToolResult]:
        from shared.schemas.errors import ErrorCodes

        results = []
        for tool in self.tools:
            try:
                results.append(await tool())
            except ToolError as e:
                results.append(
                    ToolFailure(
                        error=e.message,
                        success=False,
                        status="failed",
                        error_code=ErrorCodes.FETCH_ERROR,
                        error_summary=e.message,
                    )
                )
        return results

    def get_tool(self, name: str) -> BaseTool:
        return self.tool_map.get(name)

    def add_tool(self, tool: BaseTool):
        if tool.name in self.tool_map:
            logger.warning(f"Tool {tool.name} already exists in collection, skipping")
            return self
        self.tools += (tool,)
        self.tool_map[tool.name] = tool
        return self

    def add_tools(self, *tools: BaseTool):
        for tool in tools:
            self.add_tool(tool)
        return self
