from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from shared.config.backend_config import WORKSPACE_ROOT
from shared.schemas.task_triggers import TaskTrigger


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


class TaskTriggerStore:
    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = db_path or WORKSPACE_ROOT / "task_triggers.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                create table if not exists task_triggers (
                    trigger_id text primary key,
                    user_id text not null,
                    asset_id text not null,
                    trigger_type text not null,
                    schedule_json text not null,
                    condition_json text not null,
                    timezone text not null,
                    input_values_json text not null,
                    status text not null,
                    last_run_at text,
                    next_run_at text,
                    last_run_id text,
                    last_result_summary_json text not null,
                    last_artifact_refs_json text not null,
                    last_error_json text not null,
                    created_at text not null,
                    updated_at text not null
                )
                """
            )
            conn.execute(
                """
                create index if not exists idx_task_triggers_user_status_next
                on task_triggers(user_id, status, next_run_at)
                """
            )

    def save(self, trigger: TaskTrigger) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into task_triggers(
                    trigger_id, user_id, asset_id, trigger_type, schedule_json,
                    condition_json, timezone, input_values_json, status, last_run_at,
                    next_run_at, last_run_id, last_result_summary_json,
                    last_artifact_refs_json, last_error_json, created_at, updated_at
                )
                values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                self._to_params(trigger),
            )

    def update(self, trigger: TaskTrigger) -> None:
        updated = trigger.model_copy(update={"updated_at": utc_now()})
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                update task_triggers
                set user_id=?, asset_id=?, trigger_type=?, schedule_json=?,
                    condition_json=?, timezone=?, input_values_json=?, status=?,
                    last_run_at=?, next_run_at=?, last_run_id=?,
                    last_result_summary_json=?, last_artifact_refs_json=?,
                    last_error_json=?, created_at=?, updated_at=?
                where trigger_id=?
                """,
                (
                    updated.user_id,
                    updated.asset_id,
                    updated.trigger_type.value,
                    json.dumps(updated.schedule, ensure_ascii=False),
                    json.dumps(updated.condition, ensure_ascii=False),
                    updated.timezone,
                    json.dumps(updated.input_values, ensure_ascii=False),
                    updated.status.value,
                    self._dt(updated.last_run_at),
                    self._dt(updated.next_run_at),
                    updated.last_run_id,
                    json.dumps(updated.last_result_summary, ensure_ascii=False),
                    json.dumps(updated.last_artifact_refs, ensure_ascii=False),
                    json.dumps(updated.last_error, ensure_ascii=False),
                    self._dt(updated.created_at),
                    self._dt(updated.updated_at),
                    updated.trigger_id,
                ),
            )

    def list_by_user(self, user_id: str) -> list[TaskTrigger]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                select * from task_triggers
                where user_id=?
                order by updated_at desc, created_at desc
                """,
                (user_id,),
            ).fetchall()
        return [self._from_row(row) for row in rows]

    def get(self, trigger_id: str, user_id: str) -> Optional[TaskTrigger]:
        with self._connect() as conn:
            row = conn.execute(
                """
                select * from task_triggers
                where trigger_id=? and user_id=?
                """,
                (trigger_id, user_id),
            ).fetchone()
        return self._from_row(row) if row else None

    def delete(self, trigger_id: str, user_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cursor = conn.execute(
                "delete from task_triggers where trigger_id=? and user_id=?",
                (trigger_id, user_id),
            )
        return cursor.rowcount > 0

    def due(self, now: datetime, *, user_id: Optional[str] = None, limit: int = 50) -> list[TaskTrigger]:
        now_text = now.astimezone(timezone.utc).isoformat()
        params: list[object] = [now_text, limit]
        where = "status='active' and next_run_at is not null and next_run_at <= ?"
        if user_id:
            where += " and user_id=?"
            params = [now_text, user_id, limit]
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                select * from task_triggers
                where {where}
                order by next_run_at asc, created_at asc
                limit ?
                """,
                tuple(params),
            ).fetchall()
        return [self._from_row(row) for row in rows]

    def _to_params(self, trigger: TaskTrigger) -> tuple[object, ...]:
        return (
            trigger.trigger_id,
            trigger.user_id,
            trigger.asset_id,
            trigger.trigger_type.value,
            json.dumps(trigger.schedule, ensure_ascii=False),
            json.dumps(trigger.condition, ensure_ascii=False),
            trigger.timezone,
            json.dumps(trigger.input_values, ensure_ascii=False),
            trigger.status.value,
            self._dt(trigger.last_run_at),
            self._dt(trigger.next_run_at),
            trigger.last_run_id,
            json.dumps(trigger.last_result_summary, ensure_ascii=False),
            json.dumps(trigger.last_artifact_refs, ensure_ascii=False),
            json.dumps(trigger.last_error, ensure_ascii=False),
            self._dt(trigger.created_at),
            self._dt(trigger.updated_at),
        )

    def _from_row(self, row: sqlite3.Row) -> TaskTrigger:
        payload = dict(row)
        payload["schedule"] = json.loads(payload.pop("schedule_json") or "{}")
        payload["condition"] = json.loads(payload.pop("condition_json") or "{}")
        payload["input_values"] = json.loads(payload.pop("input_values_json") or "{}")
        payload["last_result_summary"] = json.loads(
            payload.pop("last_result_summary_json") or "{}"
        )
        payload["last_artifact_refs"] = json.loads(
            payload.pop("last_artifact_refs_json") or "[]"
        )
        payload["last_error"] = json.loads(payload.pop("last_error_json") or "{}")
        for key in ("last_run_at", "next_run_at", "created_at", "updated_at"):
            if payload.get(key):
                payload[key] = datetime.fromisoformat(payload[key])
        return TaskTrigger(**payload)

    @staticmethod
    def _dt(value: Optional[datetime]) -> Optional[str]:
        if value is None:
            return None
        return value.astimezone(timezone.utc).isoformat()
