from abc import ABC, abstractmethod

from shared.schemas.run import SharedContext
from shared.schemas.subagent import LocalMemory, SubAgentResult, SubAgentTask


class BaseSubAgent(ABC):
    """
    Base class for sub-agents in Phase 2.
    Defines the boundaries for reading SharedContext and using LocalMemory.

    This is a minimal structural base:
    - It enforces isolated LocalMemory usage per agent.
    - It ensures the agent communicates results back via SubAgentResult.
    - It does not represent a full-fledged intelligent agent platform or multi-agent market.
    """

    def __init__(self, role: str):
        self.role = role
        # LocalMemory is owned and maintained by the sub-agent
        self.local_memory = LocalMemory()

    @abstractmethod
    def execute(
        self, task: SubAgentTask, shared_context: SharedContext
    ) -> SubAgentResult:
        """
        Execute the task.

        Boundaries:
        - Read from `shared_context` for global facts and constraints.
        - DO NOT modify `shared_context` directly here.
        - Use `self.local_memory` for intermediate reasoning, tool calls, and observations.
        - Return `SubAgentResult` to transfer findings back to Coordinator.
        """
        pass
