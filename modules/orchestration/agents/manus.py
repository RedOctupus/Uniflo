from typing import Dict, List

from pydantic import Field, model_validator

from modules.business_logic.tools.normalize import DataNormalizeTool
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.prompts.manus import NEXT_STEP_PROMPT, SYSTEM_PROMPT
from modules.orchestration.runtime.tools.ask_human import AskHuman
from modules.data_ingest.tools.xhs_mediacrawler import XhsMediaCrawlerTool
from modules.orchestration.runtime.tools.lark_cli_tool import LarkCliTool
from modules.orchestration.runtime.tools.skill_registry import (
    NaturalLanguageInteractionRouteTool,
    SkillFactoryCreateTool,
    SkillRegistryListTool,
    TaskTriggerControlTool,
    TaskTriggerCreateTool,
    TaskTriggerFireTool,
    TaskTriggerGetTool,
    TaskTriggerListTool,
    TaskTriggerRunDueTool,
)
from modules.orchestration.runtime.tools.skillsmp import (
    SkillsMPDownloadAndExecuteCliTool,
    SkillsMPDownloadSkillCliTool,
    SkillsMPInstallSkillZipTool,
    SkillsMPRunLocalSkillCliTool,
    SkillsMPSearchTool,
)
from modules.orchestration.agents.toolcall import ToolCallAgent
from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.mcp import MCPClientTool, MCPClients
from modules.orchestration.runtime.tools.python_execute import PythonExecute
from modules.orchestration.runtime.tools.terminate import Terminate
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.tools import (
    SkillEngineExecuteTool,
    SkillEngineParseTool,
)
from shared.config.backend_config import config
from shared.utils.logger import logger


class Manus(ToolCallAgent):
    name: str = "Manus"
    description: str = "A versatile agent that can solve various tasks using multiple tools including MCP-based tools"

    system_prompt: str = SYSTEM_PROMPT.format(directory=config.workspace_root)
    next_step_prompt: str = NEXT_STEP_PROMPT

    max_observe: int = 10000
    max_steps: int = 20
    mcp_clients: MCPClients = Field(default_factory=MCPClients)

    available_tools: ToolCollection = Field(
        default_factory=lambda: ToolCollection(
            PythonExecute(),
            AskHuman(),
            SkillsMPSearchTool(),
            SkillsMPDownloadSkillCliTool(),
            SkillsMPInstallSkillZipTool(),
            SkillsMPRunLocalSkillCliTool(),
            SkillsMPDownloadAndExecuteCliTool(),
            DataIngestFetchTool(),
            DataNormalizeTool(),
            SkillEngineExecuteTool(),
            SkillEngineParseTool(),
            NaturalLanguageInteractionRouteTool(),
            TaskTriggerCreateTool(),
            TaskTriggerListTool(),
            TaskTriggerGetTool(),
            TaskTriggerControlTool(),
            TaskTriggerRunDueTool(),
            TaskTriggerFireTool(),
            SkillFactoryCreateTool(),
            SkillRegistryListTool(),
            CommandExecute(),
            XhsMediaCrawlerTool(),
            LarkCliTool(),
            Terminate(),
        )
    )

    special_tool_names: list[str] = Field(default_factory=lambda: [Terminate().name])
    connected_servers: Dict[str, str] = Field(default_factory=dict)
    _initialized: bool = False

    @model_validator(mode="after")
    def initialize_helper(self) -> "Manus":
        return self

    def _bind_skill_engine_tools(self) -> None:
        for tool in self.available_tools.tools:
            bind = getattr(tool, "bind_tool_collection", None)
            if callable(bind):
                bind(self.available_tools)

    @classmethod
    async def create(cls, **kwargs) -> "Manus":
        instance = cls(**kwargs)
        await instance.initialize_mcp_servers()
        instance._bind_skill_engine_tools()
        instance._initialized = True
        return instance

    async def initialize_mcp_servers(self) -> None:
        for server_id, server_config in config.mcp_config.servers.items():
            try:
                if server_config.type == "sse":
                    if server_config.url:
                        await self.connect_mcp_server(server_config.url, server_id)
                        logger.info(
                            f"Connected to MCP server {server_id} at {server_config.url}"
                        )
                elif server_config.type == "stdio":
                    if server_config.command:
                        await self.connect_mcp_server(
                            server_config.command,
                            server_id,
                            use_stdio=True,
                            stdio_args=server_config.args,
                        )
                        logger.info(
                            f"Connected to MCP server {server_id} using command {server_config.command}"
                        )
            except Exception as e:
                logger.error(f"Failed to connect to MCP server {server_id}: {e}")

    async def connect_mcp_server(
        self,
        server_url: str,
        server_id: str = "",
        use_stdio: bool = False,
        stdio_args: List[str] = None,
    ) -> None:
        if use_stdio:
            await self.mcp_clients.connect_stdio(
                server_url, stdio_args or [], server_id
            )
            self.connected_servers[server_id or server_url] = server_url
        else:
            await self.mcp_clients.connect_sse(server_url, server_id)
            self.connected_servers[server_id or server_url] = server_url
        new_tools = [
            tool for tool in self.mcp_clients.tools if tool.server_id == server_id
        ]
        self.available_tools.add_tools(*new_tools)
        self._bind_skill_engine_tools()

    async def disconnect_mcp_server(self, server_id: str = "") -> None:
        await self.mcp_clients.disconnect(server_id)
        if server_id:
            self.connected_servers.pop(server_id, None)
        else:
            self.connected_servers.clear()
        base_tools = [
            tool
            for tool in self.available_tools.tools
            if not isinstance(tool, MCPClientTool)
        ]
        self.available_tools = ToolCollection(*base_tools)
        self.available_tools.add_tools(*self.mcp_clients.tools)
        self._bind_skill_engine_tools()

    async def cleanup(self):
        if self._initialized:
            await self.disconnect_mcp_server()
            self._initialized = False

    async def think(self) -> bool:
        if not self._initialized:
            await self.initialize_mcp_servers()
            self._bind_skill_engine_tools()
            self._initialized = True
        original_prompt = self.next_step_prompt
        result = await super().think()
        self.next_step_prompt = original_prompt
        return result


__all__ = ["Manus"]
