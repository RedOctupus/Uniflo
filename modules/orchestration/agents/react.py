from abc import ABC, abstractmethod
from typing import Optional

from pydantic import Field

from modules.orchestration.agents.base import BaseAgent
from modules.orchestration.runtime.llm import LLM
from shared.schemas.runtime_messages import AgentState, Memory


class ReActAgent(BaseAgent, ABC):
    name: str
    description: Optional[str] = None
    system_prompt: Optional[str] = None
    next_step_prompt: Optional[str] = None
    llm: Optional[LLM] = Field(default_factory=LLM)
    memory: Memory = Field(default_factory=Memory)
    state: AgentState = AgentState.IDLE
    max_steps: int = 10
    current_step: int = 0

    @abstractmethod
    async def think(self) -> bool:
        pass

    @abstractmethod
    async def act(self) -> str:
        pass

    async def step(self) -> str:
        should_act = await self.think()
        if not should_act:
            return "Thinking complete - no action needed"
        return await self.act()


__all__ = ["ReActAgent"]
