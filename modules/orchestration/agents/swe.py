from typing import List

from pydantic import Field

from modules.orchestration.agents.toolcall import ToolCallAgent
from modules.orchestration.prompts.swe import SYSTEM_PROMPT
from modules.orchestration.runtime.tools import Bash, StrReplaceEditor, ToolCollection
from modules.orchestration.runtime.tools.terminate import Terminate


class SWEAgent(ToolCallAgent):
    """An agent that implements the SWEAgent paradigm for executing code and natural conversations."""

    name: str = "swe"
    description: str = "an autonomous AI programmer that interacts directly with the computer to solve tasks."

    system_prompt: str = SYSTEM_PROMPT
    next_step_prompt: str = ""

    available_tools: ToolCollection = ToolCollection(
        Bash(), StrReplaceEditor(), Terminate()
    )
    special_tool_names: List[str] = Field(default_factory=lambda: [Terminate().name])

    max_steps: int = 20


__all__ = ["SWEAgent"]
