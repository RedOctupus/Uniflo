import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from shared.config.backend_config import PROJECT_ROOT
from shared.schemas.run import (
    ArtifactRef,
    AuditRelationRef,
    CheckpointRecoveryAction,
    CheckpointStatus,
    Plan,
    PlanStatus,
    Run,
    RunCheckpoint,
    RunEventVisibility,
    RunStage,
    RunState,
    SharedContext,
)
from shared.schemas.subagent import AgentRun, AgentRunStatus


def utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _load_json(raw: Optional[str], *, default: Any) -> Any:
    if raw is None or raw == "":
        return default
    return json.loads(raw)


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
                    session_id text,
                    event_type text not null,
                    stage text,
                    state text,
                    seq integer,
                    payload_json text not null default '{}',
                    visibility text not null default 'audit',
                    timestamp text,
                    created_at text not null
                );
                create table if not exists plans (
                    plan_id text primary key,
                    run_id text not null,
                    version integer not null,
                    status text not null,
                    summary text not null,
                    steps_json text not null,
                    risks_json text not null default '[]',
                    confirmation_required integer not null default 1,
                    planner_mode text,
                    planner_fallback_reason text,
                    supersedes_plan_id text,
                    superseded_by_plan_id text,
                    created_at text not null,
                    updated_at text not null
                );
                create table if not exists artifact_refs (
                    artifact_id text primary key,
                    run_id text not null,
                    artifact_json text not null,
                    created_at text not null
                );
                create table if not exists audit_relation_refs (
                    relation_id text primary key,
                    run_id text not null,
                    relation_json text not null,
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
                    plan_id text,
                    plan_version integer,
                    checkpoint_kind text,
                    stage text not null,
                    state text,
                    status text,
                    summary text,
                    recovery_action text,
                    recovery_eligible integer not null default 0,
                    recovery_reason text,
                    shared_context_snapshot_json text not null,
                    artifact_ref_ids_json text not null default '[]',
                    relation_ref_ids_json text not null default '[]',
                    created_at text not null
                    ,
                    superseded_at text
                );
                """
            )
            self._ensure_column(conn, "run_events", "session_id", "text")
            self._ensure_column(conn, "run_events", "stage", "text")
            self._ensure_column(conn, "run_events", "state", "text")
            self._ensure_column(conn, "run_events", "seq", "integer")
            self._ensure_column(
                conn, "run_events", "visibility", "text not null default 'audit'"
            )
            self._ensure_column(conn, "run_events", "timestamp", "text")
            self._ensure_column(conn, "runs", "second_level_skill_id", "text")
            self._ensure_column(conn, "plans", "planner_mode", "text")
            self._ensure_column(conn, "plans", "planner_fallback_reason", "text")
            self._ensure_column(conn, "run_checkpoints", "plan_id", "text")
            self._ensure_column(conn, "run_checkpoints", "plan_version", "integer")
            self._ensure_column(conn, "run_checkpoints", "checkpoint_kind", "text")
            self._ensure_column(conn, "run_checkpoints", "state", "text")
            self._ensure_column(conn, "run_checkpoints", "status", "text")
            self._ensure_column(conn, "run_checkpoints", "summary", "text")
            self._ensure_column(conn, "run_checkpoints", "recovery_action", "text")
            self._ensure_column(
                conn,
                "run_checkpoints",
                "recovery_eligible",
                "integer not null default 0",
            )
            self._ensure_column(conn, "run_checkpoints", "recovery_reason", "text")
            self._ensure_column(
                conn,
                "run_checkpoints",
                "artifact_ref_ids_json",
                "text not null default '[]'",
            )
            self._ensure_column(
                conn,
                "run_checkpoints",
                "relation_ref_ids_json",
                "text not null default '[]'",
            )
            self._ensure_column(conn, "run_checkpoints", "superseded_at", "text")
            conn.execute(
                """
                create unique index if not exists idx_run_events_run_seq
                on run_events(run_id, seq)
                where seq is not null
                """
            )

    def _ensure_column(
        self, conn: sqlite3.Connection, table: str, column: str, definition: str
    ) -> None:
        columns = {
            row["name"] for row in conn.execute(f"pragma table_info({table})").fetchall()
        }
        if column not in columns:
            conn.execute(f"alter table {table} add column {column} {definition}")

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
                    second_level_skill_id = ?,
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
                    run.second_level_skill_id,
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
                _load_json(d["result_summary_json"], default=None)
                if d["result_summary_json"]
                else None
            ),
            artifact_refs=_load_json(d["artifact_refs_json"], default=[]),
            started_at=parse_dt(d["started_at"]),
            updated_at=parse_dt(d["updated_at"]),
            finished_at=parse_dt(d["finished_at"]),
        )

    def append_run_event(
        self,
        event_id: str,
        run_id: str,
        event_type: str,
        payload: Dict[str, Any],
        *,
        session_id: Optional[str] = None,
        stage: Optional[str] = None,
        state: Optional[str] = None,
        visibility: str = RunEventVisibility.audit.value,
        seq: Optional[int] = None,
        timestamp: Optional[str] = None,
    ) -> Dict[str, Any]:
        with self._lock, self._connect() as conn:
            if seq is None:
                row = conn.execute(
                    "select coalesce(max(seq), 0) as max_seq from run_events where run_id = ?",
                    (run_id,),
                ).fetchone()
                seq = int(row["max_seq"] or 0) + 1
            else:
                existing = conn.execute(
                    "select event_id from run_events where run_id = ? and seq = ?",
                    (run_id, seq),
                ).fetchone()
                if existing:
                    raise ValueError(f"RunEvent sequence conflict for {run_id} seq {seq}")
            event_time = timestamp or utc_now_iso()
            stored_payload = payload or {}
            conn.execute(
                """
                insert into run_events (
                    event_id, run_id, session_id, event_type, stage, state, seq,
                    payload_json, visibility, timestamp, created_at
                ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    run_id,
                    session_id,
                    event_type,
                    stage,
                    state,
                    seq,
                    json.dumps(stored_payload),
                    visibility,
                    event_time,
                    event_time,
                ),
            )
            return {
                "event_id": event_id,
                "run_id": run_id,
                "session_id": session_id,
                "event_type": event_type,
                "stage": stage,
                "state": state,
                "seq": seq,
                "payload": stored_payload,
                "visibility": visibility,
                "timestamp": event_time,
                "created_at": event_time,
            }

    def list_run_events(self, run_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from run_events where run_id = ? order by coalesce(seq, 0) asc, created_at asc",
                (run_id,),
            ).fetchall()
            events = []
            for r in rows:
                d = dict(r)
                events.append(
                    {
                        "event_id": d["event_id"],
                        "run_id": d["run_id"],
                        "session_id": d.get("session_id"),
                        "event_type": d["event_type"],
                        "stage": d.get("stage"),
                        "state": d.get("state"),
                        "seq": d.get("seq"),
                        "payload": _load_json(d["payload_json"], default={}),
                        "visibility": d.get("visibility") or "audit",
                        "timestamp": d.get("timestamp") or d["created_at"],
                        "created_at": d["created_at"],
                    }
                )
            return events

    def save_plan(self, plan: Plan) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into plans (
                    plan_id, run_id, version, status, summary, steps_json, risks_json,
                    confirmation_required, planner_mode, planner_fallback_reason,
                    supersedes_plan_id, superseded_by_plan_id, created_at, updated_at
                ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    plan.plan_id,
                    plan.run_id,
                    plan.version,
                    plan.status.value,
                    plan.summary,
                    json.dumps([step.model_dump(mode="json") for step in plan.steps]),
                    json.dumps(plan.risks),
                    1 if plan.confirmation_required else 0,
                    plan.planner_mode.value if plan.planner_mode is not None else None,
                    (
                        plan.planner_fallback_reason.value
                        if plan.planner_fallback_reason is not None
                        else None
                    ),
                    plan.supersedes_plan_id,
                    plan.superseded_by_plan_id,
                    plan.created_at.isoformat(),
                    plan.updated_at.isoformat(),
                ),
            )

    def update_plan_status(
        self,
        plan_id: str,
        status: PlanStatus,
        *,
        superseded_by_plan_id: Optional[str] = None,
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                update plans set status = ?, superseded_by_plan_id = ?, updated_at = ?
                where plan_id = ?
                """,
                (status.value, superseded_by_plan_id, utc_now_iso(), plan_id),
            )

    def supersede_plan(self, plan_id: str, superseded_by_plan_id: str) -> None:
        self.update_plan_status(
            plan_id,
            PlanStatus.superseded,
            superseded_by_plan_id=superseded_by_plan_id,
        )

    def get_plan(self, plan_id: str) -> Optional[Plan]:
        with self._connect() as conn:
            row = conn.execute(
                "select * from plans where plan_id = ?", (plan_id,)
            ).fetchone()
            return self._row_to_plan(row) if row else None

    def get_latest_plan(self, run_id: str) -> Optional[Plan]:
        with self._connect() as conn:
            row = conn.execute(
                """
                select * from plans
                where run_id = ?
                order by version desc, updated_at desc
                limit 1
                """,
                (run_id,),
            ).fetchone()
            return self._row_to_plan(row) if row else None

    def _row_to_plan(self, row: sqlite3.Row) -> Plan:
        d = dict(row)
        return Plan(
            plan_id=d["plan_id"],
            run_id=d["run_id"],
            version=d["version"],
            status=PlanStatus(d["status"]),
            summary=d["summary"],
            steps=_load_json(d["steps_json"], default=[]),
            risks=_load_json(d["risks_json"], default=[]),
            confirmation_required=bool(d["confirmation_required"]),
            planner_mode=d.get("planner_mode"),
            planner_fallback_reason=d.get("planner_fallback_reason"),
            supersedes_plan_id=d["supersedes_plan_id"],
            superseded_by_plan_id=d["superseded_by_plan_id"],
            created_at=datetime.fromisoformat(d["created_at"].replace("Z", "+00:00")),
            updated_at=datetime.fromisoformat(d["updated_at"].replace("Z", "+00:00")),
        )

    def save_artifact_ref(self, artifact_ref: ArtifactRef) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert or replace into artifact_refs (
                    artifact_id, run_id, artifact_json, created_at
                ) values (?, ?, ?, ?)
                """,
                (
                    artifact_ref.artifact_id,
                    artifact_ref.run_id,
                    artifact_ref.model_dump_json(),
                    artifact_ref.created_at.isoformat(),
                ),
            )

    def save_artifact_refs(self, artifact_refs: List[ArtifactRef]) -> None:
        for artifact_ref in artifact_refs:
            self.save_artifact_ref(artifact_ref)

    def list_artifact_refs(self, run_id: str) -> List[ArtifactRef]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                select artifact_json from artifact_refs
                where run_id = ?
                order by created_at asc
                """,
                (run_id,),
            ).fetchall()
            return [
                ArtifactRef.model_validate(_load_json(r["artifact_json"], default={}))
                for r in rows
            ]

    def save_audit_relation_ref(self, relation_ref: AuditRelationRef) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert or replace into audit_relation_refs (
                    relation_id, run_id, relation_json, created_at
                ) values (?, ?, ?, ?)
                """,
                (
                    relation_ref.relation_id,
                    relation_ref.run_id,
                    relation_ref.model_dump_json(),
                    relation_ref.created_at.isoformat(),
                ),
            )

    def save_audit_relation_refs(
        self, relation_refs: List[AuditRelationRef]
    ) -> None:
        for relation_ref in relation_refs:
            self.save_audit_relation_ref(relation_ref)

    def list_audit_relation_refs(self, run_id: str) -> List[AuditRelationRef]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                select relation_json from audit_relation_refs
                where run_id = ?
                order by created_at asc
                """,
                (run_id,),
            ).fetchall()
            return [
                AuditRelationRef.model_validate(
                    _load_json(r["relation_json"], default={})
                )
                for r in rows
            ]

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
                    checkpoint_id, run_id, plan_id, plan_version, checkpoint_kind, stage, state,
                    status, summary, recovery_action, recovery_eligible, recovery_reason,
                    shared_context_snapshot_json, artifact_ref_ids_json, relation_ref_ids_json,
                    created_at, superseded_at
                ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    checkpoint.checkpoint_id,
                    checkpoint.run_id,
                    checkpoint.plan_id,
                    checkpoint.plan_version,
                    checkpoint.checkpoint_kind.value,
                    checkpoint.stage.value,
                    checkpoint.state.value if checkpoint.state is not None else None,
                    checkpoint.status.value,
                    checkpoint.summary,
                    checkpoint.recovery_action.value,
                    1 if checkpoint.recovery_eligible else 0,
                    checkpoint.recovery_reason,
                    checkpoint.shared_context_snapshot.model_dump_json(),
                    json.dumps(checkpoint.artifact_ref_ids),
                    json.dumps(checkpoint.relation_ref_ids),
                    checkpoint.created_at.isoformat(),
                    checkpoint.superseded_at.isoformat()
                    if checkpoint.superseded_at is not None
                    else None,
                ),
            )

    def get_run_checkpoints(self, run_id: str) -> List[RunCheckpoint]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                select * from run_checkpoints
                where run_id = ?
                order by datetime(created_at) desc, rowid desc
                """,
                (run_id,),
            ).fetchall()
            checkpoints = []
            for r in rows:
                d = dict(r)
                checkpoints.append(
                    RunCheckpoint(
                        checkpoint_id=d["checkpoint_id"],
                        run_id=d["run_id"],
                        plan_id=d.get("plan_id"),
                        plan_version=d.get("plan_version"),
                        checkpoint_kind=d.get("checkpoint_kind") or "stage_boundary",
                        stage=RunStage(d["stage"]),
                        state=RunState(d["state"]) if d.get("state") else None,
                        status=d.get("status") or "available",
                        summary=d.get("summary"),
                        recovery_action=d.get("recovery_action") or "none",
                        recovery_eligible=bool(d.get("recovery_eligible")),
                        recovery_reason=d.get("recovery_reason"),
                        shared_context_snapshot=SharedContext.model_validate_json(
                            d["shared_context_snapshot_json"]
                        ),
                        artifact_ref_ids=_load_json(
                            d.get("artifact_ref_ids_json"), default=[]
                        ),
                        relation_ref_ids=_load_json(
                            d.get("relation_ref_ids_json"), default=[]
                        ),
                        created_at=datetime.fromisoformat(
                            d["created_at"].replace("Z", "+00:00")
                        ),
                        superseded_at=(
                            datetime.fromisoformat(
                                d["superseded_at"].replace("Z", "+00:00")
                            )
                            if d.get("superseded_at")
                            else None
                        ),
                    )
                )
            return checkpoints

    def get_latest_eligible_checkpoint(
        self,
        *,
        run_id: str,
        plan_id: Optional[str] = None,
        plan_version: Optional[int] = None,
    ) -> Optional[RunCheckpoint]:
        checkpoints = self.get_run_checkpoints(run_id)
        for checkpoint in checkpoints:
            if checkpoint.status != CheckpointStatus.available:
                continue
            if not checkpoint.recovery_eligible:
                continue
            if plan_id is not None and checkpoint.plan_id != plan_id:
                continue
            if plan_version is not None and checkpoint.plan_version != plan_version:
                continue
            return checkpoint
        return None

    def update_run_checkpoint_status(
        self,
        checkpoint_id: str,
        *,
        status: CheckpointStatus,
        recovery_eligible: Optional[bool] = None,
        recovery_reason: Optional[str] = None,
        superseded_at: Optional[datetime] = None,
    ) -> None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                select recovery_eligible, recovery_reason, superseded_at
                from run_checkpoints where checkpoint_id = ?
                """,
                (checkpoint_id,),
            ).fetchone()
            if row is None:
                raise LookupError(f"checkpoint {checkpoint_id} not found")
            conn.execute(
                """
                update run_checkpoints set
                    status = ?,
                    recovery_eligible = ?,
                    recovery_reason = ?,
                    superseded_at = ?
                where checkpoint_id = ?
                """,
                (
                    status.value,
                    (
                        int(recovery_eligible)
                        if recovery_eligible is not None
                        else row["recovery_eligible"]
                    ),
                    recovery_reason
                    if recovery_reason is not None
                    else row["recovery_reason"],
                    (
                        superseded_at.isoformat()
                        if superseded_at is not None
                        else row["superseded_at"]
                    ),
                    checkpoint_id,
                ),
            )

    def invalidate_checkpoints_for_run(
        self,
        run_id: str,
        *,
        plan_id: Optional[str] = None,
        exclude_checkpoint_ids: Optional[List[str]] = None,
        status: CheckpointStatus = CheckpointStatus.invalidated,
        recovery_reason: Optional[str] = None,
    ) -> int:
        exclude_checkpoint_ids = exclude_checkpoint_ids or []
        with self._lock, self._connect() as conn:
            clauses = ["run_id = ?", "status = ?"]
            where_params: List[Any] = [run_id, CheckpointStatus.available.value]
            if plan_id is not None:
                clauses.append("plan_id = ?")
                where_params.append(plan_id)
            if exclude_checkpoint_ids:
                placeholders = ",".join("?" * len(exclude_checkpoint_ids))
                clauses.append(f"checkpoint_id not in ({placeholders})")
                where_params.extend(exclude_checkpoint_ids)
            query = f"""
                update run_checkpoints set
                    status = ?,
                    recovery_eligible = 0,
                    recovery_reason = coalesce(?, recovery_reason),
                    superseded_at = coalesce(superseded_at, ?)
                where {' and '.join(clauses)}
            """
            params: List[Any] = [
                status.value,
                recovery_reason,
                utc_now_iso(),
                *where_params,
            ]
            return conn.execute(query, params).rowcount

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
