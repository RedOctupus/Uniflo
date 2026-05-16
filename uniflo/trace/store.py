"""Append-only JSONL trace storage."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from uniflo.data.json_store import append_jsonl
from uniflo.data.paths import get_trace_path

TraceEventType = Literal[
    "run_created",
    "agent_started",
    "run_succeeded",
    "run_failed",
    "run_cancelled",
    "tool_calls_planned",
    "tool_calls_finished",
    "asset_search_prioritized",
    "skill_read_planned",
    "workflow_planned",
    "workflow_app_rendered",
    "workflow_run_created",
    "workflow_step_started",
    "workflow_step_completed",
    "workflow_step_failed",
    "workflow_step_blocked",
    "workflow_step_waiting_user",
    "workflow_run_completed",
    "workspace_created",
    "workspace_run_attached",
    "workspace_context_resolved",
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


@dataclass(slots=True)
class TraceEvent:
    id: str
    run_id: str
    type: TraceEventType
    timestamp: str
    data: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TraceEvent":
        return cls(
            id=str(data["id"]),
            run_id=str(data["run_id"]),
            type=data["type"],
            timestamp=str(data["timestamp"]),
            data=data.get("data") if isinstance(data.get("data"), dict) else {},
        )


class TraceStore:
    """JSONL store for minimum run timeline events."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or get_trace_path()

    def append(self, run_id: str, event_type: TraceEventType, data: dict[str, Any]) -> TraceEvent:
        event = TraceEvent(
            id=f"evt_{uuid.uuid4().hex[:12]}",
            run_id=run_id,
            type=event_type,
            timestamp=utc_now(),
            data=data,
        )
        append_jsonl(self.path, event.to_dict())
        return event

    def list_for_run(self, run_id: str) -> list[TraceEvent]:
        if not self.path.exists():
            return []
        events: list[TraceEvent] = []
        with self.path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    raw = json.loads(line)
                    event = TraceEvent.from_dict(raw)
                except (KeyError, TypeError, json.JSONDecodeError):
                    continue
                if event.run_id == run_id:
                    events.append(event)
        return events

    def list_for_run_ids(self, run_ids: list[str] | set[str]) -> list[TraceEvent]:
        wanted = {run_id for run_id in run_ids if run_id}
        if not wanted or not self.path.exists():
            return []
        events: list[TraceEvent] = []
        with self.path.open(encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    raw = json.loads(line)
                    event = TraceEvent.from_dict(raw)
                except (KeyError, TypeError, json.JSONDecodeError):
                    continue
                if event.run_id in wanted:
                    events.append(event)
        return events
