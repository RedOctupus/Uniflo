"""Public API draft for the audit_trace module.

This file documents the recommended boundary for recording and querying task
and trace data. It is intentionally declaration-only.

Status: planned / recommended boundary
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from shared.schemas.trace_record import TraceRecord
    from modules.orchestration.api.models import WorkflowTask
    from shared.schemas.workflow_state import WorkflowRunResult


TaskRecord = "WorkflowTask"
WorkflowRunRecord = "WorkflowRunResult"


class AuditStoreAPI(Protocol):
    """Persist and query task state plus workflow trace data."""

    def submit_task(self, request: str) -> str:
        """Create a persisted task record and return ``task_id``."""

    def get_task(self, task_id: str) -> "WorkflowTask":
        """Return the stored task record for one workflow task."""

    def list_traces(self, task_id: str) -> list[dict[str, Any] | "TraceRecord"]:
        """Return all stored traces for a task in execution order."""

    def complete_task(self, task_id: str, result: "WorkflowRunResult") -> None:
        """Persist the completed result and its traces."""

    def fail_task(
        self,
        task_id: str,
        error: str,
        traces: list["TraceRecord"] | None = None,
    ) -> None:
        """Persist a failed task plus optional partial trace data."""


def submit_task(request: str) -> str:
    """Recommended entry for creating a task record."""
    ...


def get_task(task_id: str) -> "WorkflowTask":
    """Recommended entry for querying one task record."""
    ...


def list_traces(task_id: str) -> list[dict[str, Any] | "TraceRecord"]:
    """Recommended entry for retrieving ordered trace data."""
    ...


def complete_task(task_id: str, result: "WorkflowRunResult") -> None:
    """Recommended entry for recording successful completion."""
    ...


def fail_task(
    task_id: str,
    error: str,
    traces: list["TraceRecord"] | None = None,
) -> None:
    """Recommended entry for recording failed completion."""
    ...


INTERNALS_NOT_RECOMMENDED = (
    "modules.audit_trace.store.workflow_store",
    "future query or replay implementation details",
    "raw SQLite schema details",
)

CURRENT_ENTRYPOINTS = (
    "modules.audit_trace.store",
    "shared.schemas.trace_record",
)

