from unittest.mock import AsyncMock

import pytest

from modules.orchestration.agents.toolcall import ToolCallAgent
from shared.schemas.runtime_messages import ToolCall


def get_tool_call(name, args_dict):
    import json

    return ToolCall(
        **{
            "id": "call_1",
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(args_dict)},
        }
    )


class MockResult:
    def __init__(self, success=True):
        self.success = success


def test_toolcall_guardrails():
    agent = ToolCallAgent()

    # 1. Test domain-specific python_execute guardrail
    weather_input = {
        "code": "import requests\nrequests.get('https://api.open-meteo.com/v1/forecast')"
    }
    err = agent._check_tool_guardrails("python_execute", weather_input)
    assert err is not None
    assert "weather" in err.lower()

    xhs_input = {"code": "def parse_xiaohongshu():\n  pass"}
    err = agent._check_tool_guardrails("python_execute", xhs_input)
    assert err is not None
    assert "xiaohongshu" in err.lower()

    travel_input = {"code": "def parse_ctrip_hotel():\n  pass"}
    err = agent._check_tool_guardrails("python_execute", travel_input)
    assert err is not None
    assert "travel" in err.lower() or "hotel" in err.lower() or "trip" in err.lower()

    normal_input = {"code": "print(1+1)"}
    err = agent._check_tool_guardrails("python_execute", normal_input)
    assert err is None

    # 2. Test identical failure retry guardrail
    agent.last_tool_result = MockResult(success=False)
    agent._last_tool_call = {"name": "command_execute", "args": {"command": "ls -la"}}

    # Same args -> block
    err = agent._check_tool_guardrails("command_execute", {"command": "ls -la"})
    assert err is not None
    assert "previously failed" in err.lower()

    # Different args -> pass
    err = agent._check_tool_guardrails("command_execute", {"command": "echo 1"})
    assert err is None

    # Previous was success -> pass
    agent.last_tool_result = MockResult(success=True)
    err = agent._check_tool_guardrails("command_execute", {"command": "ls -la"})
    assert err is None


@pytest.mark.asyncio
async def test_toolcall_guardrail_integration():
    """Verify execute_tool() correctly constructs a failed ToolResult when blocked by guardrails."""
    agent = ToolCallAgent()
    # Ensure tool exists so it doesn't fail at tool lookup stage
    # "python_execute" is added by default via the ReActAgent initialization
    # but since ToolCallAgent in tests might not have the full Manus tools,
    # let's just test with a known available tool if possible, or mock it.

    # We will craft a ToolCall for python_execute that triggers travel guardrail
    args = {"code": "trip itinerary hotel"}
    call = get_tool_call("python_execute", args)

    # We need to make sure python_execute is in the tool map,
    # but we don't actually need it to execute because guardrail blocks it first.
    # However, execute_tool checks if tool is in tool_map first.
    from modules.orchestration.runtime.tools.python_execute import PythonExecute

    agent.available_tools.add_tool(PythonExecute())

    res_str = await agent.execute_tool(call)

    # Check that guardrail intercepted it
    assert "Error:" in res_str
    assert "travel planning" in res_str

    # Check that last_tool_result is a structured ToolResult with failure semantics
    assert agent.last_tool_result is not None
    assert agent.last_tool_result.success is False
    assert agent.last_tool_result.error_summary is not None
    assert "travel planning" in agent.last_tool_result.error_summary
    assert agent.last_tool_result.user_visible_result.startswith("Blocked:")
