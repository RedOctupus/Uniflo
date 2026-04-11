import pytest

from modules.orchestration.agents.toolcall import ToolCallAgent
from shared.schemas.runtime_messages import AgentState


@pytest.mark.asyncio
async def test_toolcall_agent_falls_back_to_current_thought_when_terminate_missing():
    agent = ToolCallAgent()
    agent.state = AgentState.RUNNING
    agent.current_thought = "这是工具执行后的最终总结。"
    agent.tool_calls = []

    result = await agent.act()

    assert agent.state == AgentState.FINISHED
    assert agent.final_answer == "这是工具执行后的最终总结。"
    assert result == "这是工具执行后的最终总结。"
