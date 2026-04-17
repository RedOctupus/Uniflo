__all__ = [
    "BaseAgent",
    "BrowserAgent",
    "DataAnalysis",
    "MCPAgent",
    "Manus",
    "ReActAgent",
    "SandboxManus",
    "SkillFactoryAgent",
    "SWEAgent",
    "ToolCallAgent",
    "UniFlo",
]


def __getattr__(name: str):
    if name == "BaseAgent":
        from modules.orchestration.agents.base import BaseAgent

        return BaseAgent
    if name == "BrowserAgent":
        from modules.orchestration.agents.browser import BrowserAgent

        return BrowserAgent
    if name == "ToolCallAgent":
        from modules.orchestration.agents.toolcall import ToolCallAgent

        return ToolCallAgent
    if name == "SandboxManus":
        from modules.orchestration.agents.sandbox_agent import SandboxManus

        return SandboxManus
    if name == "ReActAgent":
        from modules.orchestration.agents.react import ReActAgent

        return ReActAgent
    if name == "DataAnalysis":
        from modules.orchestration.agents.data_analysis import DataAnalysis

        return DataAnalysis
    if name == "Manus":
        from modules.orchestration.agents.manus import Manus

        return Manus
    if name == "UniFlo":
        from modules.orchestration.agents.uniflo import UniFlo

        return UniFlo
    if name == "MCPAgent":
        from modules.orchestration.agents.mcp import MCPAgent

        return MCPAgent
    if name == "SkillFactoryAgent":
        from modules.orchestration.agents.skill_factory import SkillFactoryAgent

        return SkillFactoryAgent
    if name == "SWEAgent":
        from modules.orchestration.agents.swe import SWEAgent

        return SWEAgent
    raise AttributeError(name)
