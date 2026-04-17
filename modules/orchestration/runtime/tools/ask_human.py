from modules.orchestration.runtime.tools.base import BaseTool, ToolResult


class AskHuman(BaseTool):
    """Add a tool to ask human for help."""

    name: str = "ask_human"
    description: str = "Use this tool to ask human for help."
    parameters: str = {
        "type": "object",
        "properties": {
            "inquire": {
                "type": "string",
                "description": "The question you want to ask human.",
            }
        },
        "required": ["inquire"],
    }

    async def execute(self, inquire: str) -> ToolResult:
        from shared.schemas.errors import ErrorCodes

        return ToolResult(
            output={
                "status": "waiting_input",
                "requires_input": True,
                "error_code": ErrorCodes.HUMAN_INPUT_REQUIRED,
                "user_visible_result": inquire,
            },
            success=True,
            user_visible_result=inquire,
            status="waiting_input",
            requires_input=True,
            error_code=ErrorCodes.HUMAN_INPUT_REQUIRED,
        )
