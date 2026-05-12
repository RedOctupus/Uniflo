"""Run storage and execution service."""

from __future__ import annotations

import asyncio
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from uniflo.data.json_store import read_json, write_json
from uniflo.data.paths import get_runs_path
from uniflo.runs.models import RunRecord, RunStatus
from uniflo.trace.store import TraceStore


def utc_now() -> str:
    """Return an ISO-8601 UTC timestamp."""
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def new_run_id() -> str:
    return f"run_{uuid.uuid4().hex[:12]}"


def _response_text(value: Any) -> str:
    if value is None:
        return ""
    if hasattr(value, "content"):
        return str(getattr(value, "content") or "")
    return str(value)


class RunStore:
    """JSON-file RunRecord store."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or get_runs_path()

    def _read_all(self) -> list[RunRecord]:
        raw = read_json(self.path, [])
        if not isinstance(raw, list):
            return []
        return [RunRecord.from_dict(item) for item in raw if isinstance(item, dict)]

    def _write_all(self, records: list[RunRecord]) -> None:
        write_json(self.path, [record.to_dict() for record in records])

    def create(
        self,
        input_text: str,
        *,
        workspace_id: str | None = None,
        session_key: str | None = None,
    ) -> RunRecord:
        now = utc_now()
        record = RunRecord(
            id=new_run_id(),
            status="created",
            input=input_text,
            output=None,
            error=None,
            workspace_id=workspace_id,
            session_key=session_key,
            created_at=now,
            updated_at=now,
        )
        records = self._read_all()
        records.append(record)
        self._write_all(records)
        return record

    def update(
        self,
        run_id: str,
        *,
        status: RunStatus,
        output: str | None = None,
        error: str | None = None,
    ) -> RunRecord:
        records = self._read_all()
        for index, record in enumerate(records):
            if record.id == run_id:
                updated = RunRecord(
                    id=record.id,
                    status=status,
                    input=record.input,
                    output=output,
                    error=error,
                    workspace_id=record.workspace_id,
                    session_key=record.session_key,
                    created_at=record.created_at,
                    updated_at=utc_now(),
                )
                records[index] = updated
                self._write_all(records)
                return updated
        raise KeyError(run_id)

    def set_workspace(
        self,
        run_id: str,
        *,
        workspace_id: str | None,
        session_key: str | None = None,
    ) -> RunRecord:
        records = self._read_all()
        for index, record in enumerate(records):
            if record.id == run_id:
                updated = RunRecord(
                    id=record.id,
                    status=record.status,
                    input=record.input,
                    output=record.output,
                    error=record.error,
                    workspace_id=workspace_id,
                    session_key=session_key if session_key is not None else record.session_key,
                    created_at=record.created_at,
                    updated_at=utc_now(),
                )
                records[index] = updated
                self._write_all(records)
                return updated
        raise KeyError(run_id)

    def get(self, run_id: str) -> RunRecord | None:
        for record in self._read_all():
            if record.id == run_id:
                return record
        return None

    def list(self) -> list[RunRecord]:
        return sorted(self._read_all(), key=lambda item: item.created_at, reverse=True)


class RunService:
    """Create and execute persisted runs through an existing AgentLoop."""

    def __init__(self, store: RunStore | None = None, trace_store: TraceStore | None = None) -> None:
        self.store = store or RunStore()
        self.trace_store = trace_store or TraceStore()

    async def create_and_execute(
        self,
        *,
        agent_loop: Any,
        input_text: str,
        timeout_s: float,
        extra_context: str | None = None,
        workspace_id: str | None = None,
    ) -> RunRecord:
        record = self.store.create(
            input_text,
            workspace_id=workspace_id,
            session_key=f"run:{workspace_id}" if workspace_id else None,
        )
        self.trace_store.append(
            record.id,
            "run_created",
            {"input": input_text, "workspace_id": workspace_id},
        )

        prompt = input_text
        if extra_context:
            prompt = (
                "Use the following second-level Skill as additional context.\n\n"
                f"{extra_context}\n\n"
                "Current user request:\n"
                f"{input_text}"
            )

        self.store.update(record.id, status="running")
        self.trace_store.append(record.id, "agent_started", {})

        try:
            response = await asyncio.wait_for(
                agent_loop.process_direct(
                    content=prompt,
                    session_key=f"run:{record.id}",
                    channel="api",
                    chat_id=record.id,
                    workspace_id=workspace_id,
                ),
                timeout=timeout_s,
            )
            output = _response_text(response)
            final = self.store.update(record.id, status="succeeded", output=output, error=None)
            self.trace_store.append(record.id, "run_succeeded", {"output": output})
            return final
        except asyncio.CancelledError:
            final = self.store.update(record.id, status="cancelled", output=None, error="Cancelled")
            self.trace_store.append(record.id, "run_cancelled", {"error": "Cancelled"})
            return final
        except Exception as exc:
            message = f"{type(exc).__name__}: {exc}"
            final = self.store.update(record.id, status="failed", output=None, error=message)
            self.trace_store.append(
                record.id,
                "run_failed",
                {"error": message, "traceback": traceback.format_exc(limit=8)},
            )
            return final
