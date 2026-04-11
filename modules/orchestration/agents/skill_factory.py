from pydantic import Field

from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.agents.toolcall import ToolCallAgent
from modules.orchestration.prompts.manus import NEXT_STEP_PROMPT, SYSTEM_PROMPT
from modules.orchestration.runtime.tools.skill_registry import (
    SkillFactoryCreateTool,
    SkillRegistryListTool,
)
from modules.orchestration.runtime.tools.terminate import Terminate
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from shared.config.backend_config import config


class SkillFactoryAgent(ToolCallAgent):
    name: str = "Skill_Factory"
    description: str = "Creates and manages workflow-compatible local data-ingest skills."

    system_prompt: str = SYSTEM_PROMPT.format(directory=config.workspace_root)
    next_step_prompt: str = NEXT_STEP_PROMPT

    max_observe: int = 10000
    max_steps: int = 12

    available_tools: ToolCollection = Field(
        default_factory=lambda: ToolCollection(
            SkillFactoryCreateTool(),
            SkillRegistryListTool(),
            DataIngestFetchTool(),
            Terminate(),
        )
    )


__all__ = ["SkillFactoryAgent"]
