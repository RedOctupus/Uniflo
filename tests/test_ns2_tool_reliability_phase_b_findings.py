import pytest
import asyncio
from modules.orchestration.runtime.tools.base import ToolResult, BaseTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from shared.utils.exceptions import ToolError
from shared.schemas.errors import ErrorCodes


def test_toolresult_add_with_status_and_error_code():
    res1 = ToolResult(
        output="res1",
        status="running",
        error_code="SOME_ERROR"
    )
    res2 = ToolResult(
        output="res2",
        status="failed",
        error_code=ErrorCodes.FETCH_ERROR
    )
    
    # Should not raise exception
    res_combined = res1 + res2
    
    assert res_combined.output == "res1res2"
    assert res_combined.status == "failed"  # Priority: failed > running
    assert res_combined.error_code == ErrorCodes.FETCH_ERROR  # Priority: latter one

def test_toolresult_add_degraded_priority():
    res1 = ToolResult(status="completed")
    res2 = ToolResult(status="degraded")
    
    res_combined = res1 + res2
    assert res_combined.status == "degraded"
    
    res3 = ToolResult(status="failed")
    res_combined2 = res_combined + res3
    assert res_combined2.status == "failed"


class ExceptionTool(BaseTool):
    name: str = "exception_tool"
    description: str = "Throws normal exception"

    async def execute(self, **kwargs):
        raise ValueError("Something unexpected happened")

class ToolErrorTool(BaseTool):
    name: str = "tool_error_tool"
    description: str = "Throws ToolError"

    async def execute(self, **kwargs):
        raise ToolError("Expected tool error")


@pytest.mark.asyncio
async def test_toolcollection_execute_unknown_exception():
    collection = ToolCollection(ExceptionTool(), ToolErrorTool())
    
    # Test ToolError
    res1 = await collection.execute(name="tool_error_tool", tool_input={})
    assert res1.success is False
    assert res1.status == "failed"
    assert res1.error_code == ErrorCodes.FETCH_ERROR
    assert "Expected tool error" in res1.error_summary
    
    # Test normal Exception (ValueError)
    res2 = await collection.execute(name="exception_tool", tool_input={})
    assert res2.success is False
    assert res2.status == "failed"
    assert res2.error_code == ErrorCodes.FETCH_ERROR
    assert "意外错误" in res2.error_summary
    assert "Something unexpected happened" in res2.error
    assert "Traceback" in res2.debug_output
