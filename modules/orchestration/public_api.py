"""Public API draft for the orchestration module.

This file describes the recommended system-control boundary for workflow
submission, skill execution, agent-style chat orchestration, and task/result
queries. It is a declaration-only contract and does not change runtime wiring.

Status: planned / recommended boundary
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from modules.orchestration.api.models import TaskStatus
    from shared.schemas.workflow_state import WorkflowRunResult, WorkflowState


class WorkflowServiceAPI(Protocol):
    """Run, query, and persist workflows through one stable module boundary."""

    def submit_workflow(self, request: str, **kwargs: Any) -> str:
        """Create a new workflow task and return ``task_id``."""

    def get_workflow_status(self, task_id: str) -> dict[str, Any]:
        """Return task state plus trace summary for one workflow task."""

    def get_workflow_result(self, task_id: str) -> "WorkflowRunResult | dict[str, Any]":
        """Return the completed workflow result payload for one task."""

    def run_ad_hoc_workflow(self, request: str, **kwargs: Any) -> "WorkflowState":
        """Run a temporary workflow that has not been saved as a template."""

    def save_workflow_template(self, workflow: dict[str, Any], **kwargs: Any) -> str:
        """Persist a reusable workflow template and return its identifier."""


class AgentChatAPI(Protocol):
    """Expose a reusable agent/chat surface without leaking runtime internals."""

    def run_chat(self, prompt: str, **kwargs: Any) -> dict[str, Any]:
        """Execute one agent request and return a structured response payload."""

    def stream_chat(self, prompt: str, **kwargs: Any) -> Any:
        """Execute one agent request and return a streaming response object."""

    def get_agent_status(self) -> dict[str, Any]:
        """Return readiness, health, and real runtime availability for chat runtime."""


class SkillExecutionAPI(Protocol):
    """Execute or inspect a skill through orchestration-owned runtime tools."""

    def skill_engine_execute(self, **kwargs: Any) -> dict[str, Any]:
        """Run a local or remote skill and return its execution report."""

    def skill_engine_parse(self, **kwargs: Any) -> dict[str, Any]:
        """Parse a skill definition and return its structured execution plan."""


def submit_workflow(request: str, **kwargs: Any) -> str:
    """Recommended entry for creating a new workflow task."""
    ...


def get_workflow_status(task_id: str) -> dict[str, Any]:
    """Recommended entry for querying task state and trace summary."""
    ...


def get_workflow_result(task_id: str) -> "WorkflowRunResult | dict[str, Any]":
    """Recommended entry for retrieving a completed workflow result."""
    ...


def run_ad_hoc_workflow(request: str, **kwargs: Any) -> "WorkflowState":
    """Recommended entry for running a one-off workflow graph."""
    ...


def save_workflow_template(workflow: dict[str, Any], **kwargs: Any) -> str:
    """Recommended entry for saving a reusable workflow definition."""
    ...


def run_chat(prompt: str, **kwargs: Any) -> dict[str, Any]:
    """Recommended entry for one-shot agent execution through the API runtime."""
    ...


def stream_chat(prompt: str, **kwargs: Any) -> Any:
    """Recommended entry for SSE-style agent execution."""
    ...


def get_agent_status() -> dict[str, Any]:
    """Recommended entry for agent readiness and real runtime availability inspection."""
    ...


def execute_skill(**kwargs: Any) -> dict[str, Any]:
    """Recommended entry for skill execution through orchestration."""
    ...


def parse_skill(**kwargs: Any) -> dict[str, Any]:
    """Recommended entry for skill parsing without execution."""
    ...


INTERNALS_NOT_RECOMMENDED = (
    "modules.orchestration.runtime",
    "modules.orchestration.agents",
    "modules.orchestration.planning",
)

CURRENT_ENTRYPOINTS = (
    "modules.orchestration.api",
    "modules.orchestration.skill_runtime.tools",
    "apps/api/main.py",
    "apps/agent_cli/main.py",
)
