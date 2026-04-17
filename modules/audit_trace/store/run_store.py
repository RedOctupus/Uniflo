import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from shared.config.backend_config import PROJECT_ROOT
from shared.schemas.run import Run, RunCheckpoint, RunStage, RunState, SharedContext
from shared.schemas.subagent import AgentRun, AgentRunStatus


def utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


class RunStore:
    def __init__(self, db_path: Optional[Path] = None) -> None:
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
                create table if not exists runs (
                    run_id text primary key,
                    entry_type text not null,
                    second_level_skill_id text,
                    user_id text,
                    source_job_id text,
                    goal text,
                    status text not null,
                    stage text not null,
                    shared_context_json text not null default '{}',
                    result_summary_json text,
                    artifact_refs_json text not null default '[]',
                    started_at text,
                    updated_at text,
                    finished_at text
                );
                create table if not exists run_events (
                    event_id text primary key,
                    run_id text not null,
                    event_type text not null,
                    payload_json text not null default '{}',
                    created_at text not null
                );
                create table if not exists agent_runs (
                    agent_run_id text primary key,
                    run_id text not null,
                    subtask_id text,
                    agent_role text not null,
                    parent_agent_run_id text,
                    input_summary text,
                    local_context_ref text,
                    status text not null,
                    started_at text,
                    finished_at text,
                    output_summary text
                );
                create table if not exists run_checkpoints (
                    checkpoint_id text primary key,
                    run_id text not null,
                    stage text not null,
                    shared_context_snapshot_json text not null,
                    created_at text not null
                );
                """
            )

    def create_run(self, run: Run) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into runs (
                    run_id, entry_type, second_level_skill_id, user_id, source_job_id, goal, status, stage,
                    shared_context_json, result_summary_json, artifact_refs_json,
                    started_at, updated_at, finished_at
                ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.run_id,
                    run.entry_type,
                    run.second_level_skill_id,
                    run.user_id,
                    run.source_job_id,
                    run.goal,
                    run.status.value,
                    run.stage.value,
                    run.shared_context.model_dump_json(),
                    (
                        json.dumps(run.result_summary)
                        if run.result_summary is not None
                        else None
                    ),
                    json.dumps(run.artifact_refs),
                    run.started_at.isoformat() if run.started_at else None,
                    run.updated_at.isoformat() if run.updated_at else None,
                    run.finished_at.isoformat() if run.finished_at else None,
                ),
            )

    def update_run(self, run: Run) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                update runs set
                    status = ?,
                    stage = ?,
                    shared_context_json = ?,
                    result_summary_json = ?,
                    artifact_refs_json = ?,
                    updated_at = ?,
                    finished_at = ?
                where run_id = ?
                """,
                (
                    run.status.value,
                    run.stage.value,
                    run.shared_context.model_dump_json(),
                    (
                        json.dumps(run.result_summary)
                        if run.result_summary is not None
                        else None
                    ),
                    json.dumps(run.artifact_refs),
                    run.updated_at.isoformat() if run.updated_at else None,
                    run.finished_at.isoformat() if run.finished_at else None,
                    run.run_id,
                ),
            )

    def get_run(self, run_id: str) -> Optional[Run]:
        with self._connect() as conn:
            row = conn.execute(
                "select * from runs where run_id = ?", (run_id,)
            ).fetchone()
            if not row:
                return None
            return self._row_to_run(row)

    def list_runs(self, limit: int = 50, offset: int = 0) -> List[Run]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from runs order by started_at desc nulls last, updated_at desc limit ? offset ?",
                (limit, offset),
            ).fetchall()
            return [self._row_to_run(r) for r in rows]

    def get_runs_by_job_id(
        self, job_id: str, limit: int = 50, offset: int = 0
    ) -> List[Run]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from runs where source_job_id = ? order by started_at desc nulls last, updated_at desc limit ? offset ?",
                (job_id, limit, offset),
            ).fetchall()
            return [self._row_to_run(r) for r in rows]

    def _row_to_run(self, row: sqlite3.Row) -> Run:
        d = dict(row)
        shared_context = SharedContext.model_validate_json(d["shared_context_json"])

        def parse_dt(dt_str: Optional[str]) -> Optional[datetime]:
            if not dt_str:
                return None
            return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))

        return Run(
            run_id=d["run_id"],
            entry_type=d["entry_type"],
            second_level_skill_id=d["second_level_skill_id"],
            user_id=d["user_id"],
            source_job_id=d["source_job_id"],
            goal=d["goal"],
            status=RunState(d["status"]),
            stage=RunStage(d["stage"]),
            shared_context=shared_context,
            result_summary=(
                json.loads(d["result_summary_json"])
                if d["result_summary_json"]
                else None
            ),
            artifact_refs=json.loads(d["artifact_refs_json"]),
            started_at=parse_dt(d["started_at"]),
            updated_at=parse_dt(d["updated_at"]),
            finished_at=parse_dt(d["finished_at"]),
        )

    def append_run_event(
        self, event_id: str, run_id: str, event_type: str, payload: Dict[str, Any]
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into run_events (
                    event_id, run_id, event_type, payload_json, created_at
                ) values (?, ?, ?, ?, ?)
                """,
                (event_id, run_id, event_type, json.dumps(payload), utc_now_iso()),
            )

    def list_run_events(self, run_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from run_events where run_id = ? order by created_at asc",
                (run_id,),
            ).fetchall()
            events = []
            for r in rows:
                d = dict(r)
                events.append(
                    {
                        "event_id": d["event_id"],
                        "run_id": d["run_id"],
                        "event_type": d["event_type"],
                        "payload": json.loads(d["payload_json"]),
                        "created_at": d["created_at"],
                    }
                )
            return events

    def create_agent_run(self, agent_run: AgentRun) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into agent_runs (
                    agent_run_id, run_id, subtask_id, agent_role, parent_agent_run_id,
                    input_summary, local_context_ref, status, started_at, finished_at, output_summary
                ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    agent_run.agent_run_id,
                    agent_run.run_id,
                    agent_run.subtask_id,
                    agent_run.agent_role,
                    agent_run.parent_agent_run_id,
                    agent_run.input_summary,
                    agent_run.local_context_ref,
                    agent_run.status.value,
                    agent_run.started_at.isoformat() if agent_run.started_at else None,
                    (
                        agent_run.finished_at.isoformat()
                        if agent_run.finished_at
                        else None
                    ),
                    agent_run.output_summary,
                ),
            )

    def update_agent_run(self, agent_run: AgentRun) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                update agent_runs set
                    status = ?,
                    started_at = ?,
                    finished_at = ?,
                    output_summary = ?
                where agent_run_id = ?
                """,
                (
                    agent_run.status.value,
                    agent_run.started_at.isoformat() if agent_run.started_at else None,
                    (
                        agent_run.finished_at.isoformat()
                        if agent_run.finished_at
                        else None
                    ),
                    agent_run.output_summary,
                    agent_run.agent_run_id,
                ),
            )

    def get_agent_run(self, agent_run_id: str) -> Optional[AgentRun]:
        with self._connect() as conn:
            row = conn.execute(
                "select * from agent_runs where agent_run_id = ?", (agent_run_id,)
            ).fetchone()
            if not row:
                return None
            return self._row_to_agent_run(row)

    def list_agent_runs(self, run_id: str) -> List[AgentRun]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from agent_runs where run_id = ? order by started_at asc nulls last",
                (run_id,),
            ).fetchall()
            return [self._row_to_agent_run(r) for r in rows]

    def _row_to_agent_run(self, row: sqlite3.Row) -> AgentRun:
        d = dict(row)

        def parse_dt(dt_str: Optional[str]) -> Optional[datetime]:
            if not dt_str:
                return None
            return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))

        return AgentRun(
            agent_run_id=d["agent_run_id"],
            run_id=d["run_id"],
            subtask_id=d["subtask_id"],
            agent_role=d["agent_role"],
            parent_agent_run_id=d["parent_agent_run_id"],
            input_summary=d["input_summary"],
            local_context_ref=d["local_context_ref"],
            status=AgentRunStatus(d["status"]),
            started_at=parse_dt(d["started_at"]),
            finished_at=parse_dt(d["finished_at"]),
            output_summary=d["output_summary"],
        )

    def save_run_checkpoint(self, checkpoint: RunCheckpoint) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into run_checkpoints (
                    checkpoint_id, run_id, stage, shared_context_snapshot_json, created_at
                ) values (?, ?, ?, ?, ?)
                """,
                (
                    checkpoint.checkpoint_id,
                    checkpoint.run_id,
                    checkpoint.stage.value,
                    checkpoint.shared_context_snapshot.model_dump_json(),
                    checkpoint.created_at.isoformat(),
                ),
            )

    def get_run_checkpoints(self, run_id: str) -> List[RunCheckpoint]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from run_checkpoints where run_id = ? order by created_at desc",
                (run_id,),
            ).fetchall()
            checkpoints = []
            for r in rows:
                d = dict(r)
                checkpoints.append(
                    RunCheckpoint(
                        checkpoint_id=d["checkpoint_id"],
                        run_id=d["run_id"],
                        stage=RunStage(d["stage"]),
                        shared_context_snapshot=SharedContext.model_validate_json(
                            d["shared_context_snapshot_json"]
                        ),
                        created_at=datetime.fromisoformat(
                            d["created_at"].replace("Z", "+00:00")
                        ),
                    )
                )
            return checkpoints

    def cleanup_old_runs(self, days_to_keep: int) -> dict:
        from datetime import timedelta

        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days_to_keep)
        cutoff_iso = cutoff_date.isoformat().replace("+00:00", "Z")

        with self._lock, self._connect() as conn:
            # Find runs older than cutoff (using started_at as reference, fallback to updated_at)
            rows = conn.execute(
                "select run_id from runs where coalesce(started_at, updated_at) < ?",
                (cutoff_iso,),
            ).fetchall()
            run_ids = [r["run_id"] for r in rows]

            if not run_ids:
                return {
                    "deleted_runs": 0,
                    "deleted_events": 0,
                    "deleted_checkpoints": 0,
                    "deleted_agent_runs": 0,
                }

            placeholders = ",".join("?" * len(run_ids))

            events_deleted = conn.execute(
                f"delete from run_events where run_id in ({placeholders})", run_ids
            ).rowcount
            checkpoints_deleted = conn.execute(
                f"delete from run_checkpoints where run_id in ({placeholders})", run_ids
            ).rowcount
            agent_runs_deleted = conn.execute(
                f"delete from agent_runs where run_id in ({placeholders})", run_ids
            ).rowcount
            runs_deleted = conn.execute(
                f"delete from runs where run_id in ({placeholders})", run_ids
            ).rowcount

            return {
                "deleted_runs": runs_deleted,
                "deleted_events": events_deleted,
                "deleted_checkpoints": checkpoints_deleted,
                "deleted_agent_runs": agent_runs_deleted,
            }
