from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from shared.config.backend_config import PROJECT_ROOT
from modules.orchestration.api.models import TaskStatus, WorkflowTask
from modules.orchestration.workflow.models import WorkflowRunResult, WorkflowTrace


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace(
        "+00:00", "Z"
    )


class WorkflowStore:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or PROJECT_ROOT / "workspace" / "openuniflo.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                create table if not exists workflow_tasks (
                    task_id text primary key,
                    request text not null,
                    status text not null,
                    created_at text not null,
                    updated_at text not null,
                    workflow_id text not null default '',
                    result_json text not null default '{}',
                    error text not null default ''
                );
                create table if not exists workflow_traces (
                    id integer primary key autoincrement,
                    task_id text not null,
                    step_id text not null,
                    trace_json text not null
                );
                """
            )

    def requeue_running_tasks(self) -> None:
        now = utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                "update workflow_tasks set status=?, updated_at=? where status=?",
                (TaskStatus.QUEUED.value, now, TaskStatus.RUNNING.value),
            )

    def submit_task(self, request: str) -> str:
        task_id = f"task_{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into workflow_tasks(task_id, request, status, created_at, updated_at)
                values (?, ?, ?, ?, ?)
                """,
                (task_id, request, TaskStatus.QUEUED.value, now, now),
            )
        return task_id

    def claim_next_task(self) -> Optional[WorkflowTask]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "select * from workflow_tasks where status=? order by created_at asc limit 1",
                (TaskStatus.QUEUED.value,),
            ).fetchone()
            if row is None:
                return None
            now = utc_now_iso()
            conn.execute(
                "update workflow_tasks set status=?, updated_at=? where task_id=?",
                (TaskStatus.RUNNING.value, now, row["task_id"]),
            )
            payload = dict(row)
            payload["status"] = TaskStatus.RUNNING.value
            payload["updated_at"] = now
            payload["result_json"] = json.loads(payload["result_json"])
            return WorkflowTask(**payload)

    def complete_task(self, task_id: str, result: WorkflowRunResult) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute("delete from workflow_traces where task_id=?", (task_id,))
            for trace in result.traces:
                conn.execute(
                    "insert into workflow_traces(task_id, step_id, trace_json) values (?, ?, ?)",
                    (task_id, trace.step_id, trace.model_dump_json()),
                )
            conn.execute(
                """
                update workflow_tasks
                set status=?, updated_at=?, workflow_id=?, result_json=?, error=''
                where task_id=?
                """,
                (
                    TaskStatus.COMPLETED.value,
                    now,
                    result.workflow_id,
                    result.model_dump_json(),
                    task_id,
                ),
            )

    def fail_task(self, task_id: str, error: str, traces: Optional[List[WorkflowTrace]] = None) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            if traces is not None:
                conn.execute("delete from workflow_traces where task_id=?", (task_id,))
                for trace in traces:
                    conn.execute(
                        "insert into workflow_traces(task_id, step_id, trace_json) values (?, ?, ?)",
                        (task_id, trace.step_id, trace.model_dump_json()),
                    )
            conn.execute(
                "update workflow_tasks set status=?, updated_at=?, error=? where task_id=?",
                (TaskStatus.FAILED.value, now, error, task_id),
            )

    def get_task(self, task_id: str) -> WorkflowTask:
        with self._connect() as conn:
            row = conn.execute(
                "select * from workflow_tasks where task_id=?",
                (task_id,),
            ).fetchone()
            if row is None:
                raise KeyError(task_id)
            payload = dict(row)
            payload["result_json"] = json.loads(payload["result_json"])
            return WorkflowTask(**payload)

    def list_traces(self, task_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "select trace_json from workflow_traces where task_id=? order by id asc",
                (task_id,),
            ).fetchall()
        return [json.loads(row["trace_json"]) for row in rows]


workflow_store = WorkflowStore()
