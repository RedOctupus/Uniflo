from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class SubAgentTaskStatus(str, Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class AgentRunStatus(str, Enum):
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class LocalMemory(BaseModel):
    """
    LocalMemory: The private context for a specific sub-agent.
    """

    messages: List[Dict[str, Any]] = Field(default_factory=list)
    observations: List[Dict[str, Any]] = Field(default_factory=list)
    intermediate_facts: Dict[str, Any] = Field(default_factory=dict)
    failures: List[Dict[str, Any]] = Field(default_factory=list)


class SubAgentTask(BaseModel):
    """
    SubAgentTask: The task unit dispatched by the Coordinator to a sub-agent.
    """

    task_id: str
    run_id: str
    assigned_role: str
    objective: str
    input_contract: Dict[str, Any] = Field(default_factory=dict)
    dependencies: List[str] = Field(default_factory=list)
    priority: int = 0
    status: SubAgentTaskStatus = SubAgentTaskStatus.pending


class AgentRun(BaseModel):
    """
    AgentRun: An execution record of a specific agent within a Run.
    """

    agent_run_id: str
    run_id: str
    agent_role: str
    parent_agent_run_id: Optional[str] = None
    subtask_id: Optional[str] = None
    input_summary: Optional[str] = None
    local_context_ref: Optional[str] = None
    status: AgentRunStatus = AgentRunStatus.running
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    output_summary: Optional[str] = None


class SubAgentResult(BaseModel):
    """
    SubAgentResult: The standard result object returned by the sub-agent to the Coordinator after completing a task.
    """

    task_id: str
    agent_run_id: str
    summary: str
    structured_output: Dict[str, Any] = Field(default_factory=dict)
    artifact_refs: List[str] = Field(default_factory=list)
    evidence_refs: List[str] = Field(default_factory=list)
    next_action_hint: Optional[str] = None
