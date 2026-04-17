from modules.orchestration.runtime.tools.base import BaseTool


_TERMINATE_DESCRIPTION = """Terminate the interaction when the request is met OR if the assistant cannot proceed further with the task.
When you have finished all the tasks, call this tool to end the work."""


class Terminate(BaseTool):
    name: str = "terminate"
    description: str = _TERMINATE_DESCRIPTION
    parameters: dict = {
        "type": "object",
        "properties": {
            "status": {
                "type": "string",
                "description": "The finish status of the interaction.",
                "enum": ["success", "failure"],
            },
            "final_answer": {
                "type": "string",
                "description": "The formal final answer to display to the user. This is REQUIRED.",
            }
        },
        "required": ["status", "final_answer"],
    }

    async def execute(self, status: str, final_answer: str = "") -> "ToolResult":
        from modules.orchestration.runtime.tools.base import ToolResult
        
        if status == "success" and not final_answer.strip():
            return ToolResult(
                error="Validation Error: 'final_answer' cannot be empty when status is 'success'.",
                success=False,
                error_summary="最终答案不能为空",
                status="failed",
            )
        
        msg = f"The interaction has been completed with status: {status}"
        return ToolResult(
            output=msg,
            success=(status == "success"),
            user_visible_result=final_answer,
            status="completed" if status == "success" else "failed",
            degraded=False,
        )
