"""Public API draft for the audit_trace module.

This file documents the recommended boundary for recording and querying task
and trace data. It is intentionally declaration-only.

Status: planned / recommended boundary
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from shared.schemas.trace_record import TraceRecord
    from shared.schemas.workflow_state import WorkflowTask
    from shared.schemas.workflow_state import WorkflowRunResult


TaskRecord = "WorkflowTask"
WorkflowRunRecord = "WorkflowRunResult"


def submit_task(request: str) -> str:
    """Recommended entry for creating a task record."""
    from modules.audit_trace.store import workflow_store
    return workflow_store.submit_task(request)


def get_task(task_id: str) -> "WorkflowTask":
    """Recommended entry for querying one task record."""
    from modules.audit_trace.store import workflow_store
    return workflow_store.get_task(task_id)


def list_traces(task_id: str) -> list[dict[str, Any] | "TraceRecord"]:
    """Recommended entry for retrieving ordered trace data."""
    from modules.audit_trace.store import workflow_store
    return workflow_store.list_traces(task_id)


def complete_task(task_id: str, result: "WorkflowRunResult") -> None:
    """Recommended entry for recording successful completion."""
    from modules.audit_trace.store import workflow_store
    return workflow_store.complete_task(task_id, result)


def fail_task(
    task_id: str,
    error: str,
    traces: list["TraceRecord"] | None = None,
) -> None:
    """Recommended entry for recording failed completion."""
    from modules.audit_trace.store import workflow_store
    return workflow_store.fail_task(task_id, error, traces)


INTERNALS_NOT_RECOMMENDED = (
    "modules.audit_trace.store.workflow_store",
    "future query or replay implementation details",
    "raw SQLite schema details",
)

CURRENT_ENTRYPOINTS = (
    "modules.audit_trace.public_api",
    "shared.schemas.trace_record",
)

