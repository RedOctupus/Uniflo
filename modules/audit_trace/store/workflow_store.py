from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from shared.config.backend_config import PROJECT_ROOT
from shared.schemas.workflow_state import TaskStatus, WorkflowTask, WorkflowRunResult
from shared.schemas.trace_record import WorkflowTrace
from shared.schemas.assets import (
    SecondLevelSkillAsset,
    SecondLevelSkillTemplate,
    UserSkillAsset,
    UserWorkflowAsset,
    WorkflowTemplate,
)
from shared.schemas.background_jobs import BackgroundJob
from shared.schemas.market import MarketItem


def utc_now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


class WorkflowStore:
    CHAT_RUNNING_STALE_TIMEOUT = timedelta(minutes=2)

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
                create table if not exists chat_sessions (
                    session_id text primary key,
                    created_at text not null,
                    updated_at text not null,
                    status text not null default 'active',
                    metadata_json text not null default '{}',
                    error text not null default ''
                );

                create table if not exists workflow_templates (
                    template_id text primary key,
                    name text not null,
                    description text not null,
                    category text not null,
                    tags text not null,
                    source_type text not null,
                    definition_json text not null,
                    created_from_task_id text,
                    created_at text not null,
                    updated_at text not null
                );
                create table if not exists user_workflow_assets (
                    asset_id text primary key,
                    template_id text not null,
                    user_id text not null,
                    display_name text not null,
                    status text not null,
                    installed_from_market_id text,
                    created_at text not null
                );
                create table if not exists user_skill_assets (
                    asset_id text primary key,
                    skill_id text not null,
                    user_id text not null,
                    display_name text not null,
                    installed_from_market_id text,
                    created_at text not null
                );
                create table if not exists market_items (
                    market_id text primary key,
                    item_type text not null,
                    source_second_level_skill_id text,
                    source_skill_id text,
                    name text not null,
                    description text not null,
                    category text not null,
                    tags text not null,
                    publisher text not null,
                    published_at text not null,
                    status text not null,
                    metadata_json text not null
                );
                create table if not exists background_jobs (
                    job_id text primary key,
                    template_id text not null,
                    user_id text not null,
                    name text not null,
                    schedule_type text not null,
                    schedule_config_json text not null,
                    status text not null,
                    last_run_at text,
                    next_run_at text,
                    created_at text not null,
                    updated_at text not null
                );
                create table if not exists chat_messages (
                    id integer primary key autoincrement,
                    session_id text not null,
                    message_order integer not null,
                    role text not null,
                    content text not null,
                    status text not null default 'completed',
                    metadata_json text not null default '{}',
                    created_at text not null
                );

                create table if not exists second_level_skill_templates (
                    second_level_skill_id text primary key,
                    name text not null,
                    description text not null,
                    category text not null,
                    tags text not null,
                    source_run_id text,
                    input_contract_summary text not null,
                    output_contract_summary text not null,
                    dependency_summary text not null,
                    definition_summary text not null,
                    created_at text not null,
                    updated_at text not null
                );

                create table if not exists second_level_skill_assets (
                    asset_id text primary key,
                    second_level_skill_id text not null,
                    user_id text not null,
                    display_name text not null,
                    status text not null,
                    installed_from_market_id text,
                    created_at text not null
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

    def recover_running_chat_sessions(self) -> None:
        with self._connect() as conn:
            conn.execute(
                "update chat_sessions set status=? where status=?",
                ("active", "running"),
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

    def fail_task(
        self, task_id: str, error: str, traces: Optional[List[WorkflowTrace]] = None
    ) -> None:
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

    def create_chat_session(self, session_id: Optional[str] = None) -> str:
        sid = session_id or f"chat_{uuid.uuid4().hex[:12]}"
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into chat_sessions(session_id, created_at, updated_at, status, metadata_json, error)
                values (?, ?, ?, 'active', '{}', '')
                on conflict(session_id) do update set updated_at=excluded.updated_at
                """,
                (sid, now, now),
            )
        return sid

    def update_chat_session(
        self,
        session_id: str,
        *,
        status: str,
        metadata: Optional[Dict[str, Any]] = None,
        error: str = "",
    ) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into chat_sessions(session_id, created_at, updated_at, status, metadata_json, error)
                values (?, ?, ?, ?, ?, ?)
                on conflict(session_id) do update
                set updated_at=excluded.updated_at,
                    status=excluded.status,
                    metadata_json=excluded.metadata_json,
                    error=excluded.error
                """,
                (
                    session_id,
                    now,
                    now,
                    status,
                    json.dumps(metadata or {}, ensure_ascii=False),
                    error,
                ),
            )

    def get_chat_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self._connect() as conn:
            row = conn.execute(
                """
                select session_id, created_at, updated_at, status, metadata_json, error
                from chat_sessions
                where session_id=?
                """,
                (session_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "session_id": row["session_id"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "status": row["status"],
            "metadata": json.loads(row["metadata_json"] or "{}"),
            "error": row["error"],
        }

    def get_chat_session_metadata(self, session_id: str) -> Dict[str, Any]:
        session = self.get_chat_session(session_id)
        return dict(session.get("metadata") or {}) if session else {}

    def update_chat_session_metadata(
        self,
        session_id: str,
        *,
        updates: Optional[Dict[str, Any]] = None,
        remove_keys: Optional[List[str]] = None,
        status: Optional[str] = None,
        error: str = "",
    ) -> Dict[str, Any]:
        metadata = self.get_chat_session_metadata(session_id)
        for key in remove_keys or []:
            metadata.pop(key, None)
        if updates:
            metadata.update(updates)
        current = self.get_chat_session(session_id) or {}
        self.update_chat_session(
            session_id,
            status=status or current.get("status") or "active",
            metadata=metadata,
            error=error,
        )
        return metadata

    def touch_chat_session(
        self,
        session_id: str,
        *,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            if metadata is None:
                conn.execute(
                    "update chat_sessions set updated_at=? where session_id=?",
                    (now, session_id),
                )
                return
            conn.execute(
                """
                update chat_sessions
                set updated_at=?, metadata_json=?
                where session_id=?
                """,
                (now, json.dumps(metadata, ensure_ascii=False), session_id),
            )

    def append_chat_message(
        self,
        session_id: str,
        *,
        role: str,
        content: str,
        status: str = "completed",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "select coalesce(max(message_order), 0) as max_order from chat_messages where session_id=?",
                (session_id,),
            ).fetchone()
            next_order = int(row["max_order"]) + 1
            conn.execute(
                """
                insert into chat_messages(session_id, message_order, role, content, status, metadata_json, created_at)
                values (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    next_order,
                    role,
                    content,
                    status,
                    json.dumps(metadata or {}, ensure_ascii=False),
                    now,
                ),
            )
            conn.execute(
                "update chat_sessions set updated_at=? where session_id=?",
                (now, session_id),
            )

    def get_chat_messages(self, session_id: str) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                select role, content, status, metadata_json, created_at
                , id
                from chat_messages
                where session_id=?
                order by message_order asc, id asc
                """,
                (session_id,),
            ).fetchall()
        return [
            {
                "id": row["id"],
                "role": row["role"],
                "content": row["content"],
                "status": row["status"],
                "metadata": json.loads(row["metadata_json"] or "{}"),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def get_chat_sessions(self, limit: int = 50) -> List[Dict[str, Any]]:
        stale_before = (
            datetime.now(timezone.utc) - self.CHAT_RUNNING_STALE_TIMEOUT
        ).replace(microsecond=0)
        self._normalize_stale_running_chat_sessions(stale_before)
        with self._connect() as conn:
            rows = conn.execute(
                """
                select s.session_id, s.status, s.updated_at,
                       (select content from chat_messages m where m.session_id = s.session_id and m.role = 'user' order by message_order asc, id asc limit 1) as first_user_message,
                       (select content from chat_messages m where m.session_id = s.session_id order by message_order desc, id desc limit 1) as last_message,
                       (select role from chat_messages m where m.session_id = s.session_id order by message_order desc, id desc limit 1) as last_role
                from chat_sessions s
                order by s.updated_at desc
                limit ?
                """,
                (limit,),
            ).fetchall()
        
        sessions = []
        for row in rows:
            title_msg = row["first_user_message"]
            if not title_msg:
                title_msg = row["last_message"]
            
            # Avoid using purely error/terminated states as title if possible
            if title_msg and (title_msg.startswith("Processing failed") or title_msg.startswith("Terminated")):
                title_msg = "会话执行异常"

            sessions.append({
                "session_id": row["session_id"],
                "status": row["status"],
                "updated_at": row["updated_at"],
                "last_message_summary": title_msg[:100] if title_msg else None,
                "last_message_role": row["last_role"],
            })
        return sessions

    def _normalize_stale_running_chat_sessions(self, stale_before: datetime) -> None:
        stale_before_iso = stale_before.isoformat().replace("+00:00", "Z")
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                update chat_sessions
                set status=?
                where status=? and updated_at < ?
                """,
                ("active", "running", stale_before_iso),
            )

    # --- Assets ---
    def save_workflow_template(self, template: WorkflowTemplate) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "insert into workflow_templates(template_id, name, description, category, tags, source_type, definition_json, created_from_task_id, created_at, updated_at) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    template.template_id,
                    template.name,
                    template.description,
                    template.category,
                    json.dumps(template.tags),
                    template.source_type,
                    json.dumps(template.definition_json),
                    template.created_from_task_id,
                    template.created_at.isoformat(),
                    template.updated_at.isoformat(),
                ),
            )

    def save_user_workflow_asset(self, asset: UserWorkflowAsset) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "insert into user_workflow_assets(asset_id, template_id, user_id, display_name, status, installed_from_market_id, created_at) values (?, ?, ?, ?, ?, ?, ?)",
                (
                    asset.asset_id,
                    asset.template_id,
                    asset.user_id,
                    asset.display_name,
                    asset.status,
                    asset.installed_from_market_id,
                    asset.created_at.isoformat(),
                ),
            )

    def get_user_workflow_assets(self, user_id: str) -> List[UserWorkflowAsset]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from user_workflow_assets where user_id=?", (user_id,)
            ).fetchall()
            assets = []
            for row in rows:
                d = dict(row)
                assets.append(UserWorkflowAsset(**d))
            return assets

    def delete_user_workflow_asset(self, asset_id: str, user_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "delete from user_workflow_assets where asset_id=? and user_id=?",
                (asset_id, user_id),
            )

    def update_user_workflow_asset_name(
        self, asset_id: str, user_id: str, display_name: str
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "update user_workflow_assets set display_name=? where asset_id=? and user_id=?",
                (display_name, asset_id, user_id),
            )

    def save_user_skill_asset(self, asset: UserSkillAsset) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "insert into user_skill_assets(asset_id, skill_id, user_id, display_name, installed_from_market_id, created_at) values (?, ?, ?, ?, ?, ?)",
                (
                    asset.asset_id,
                    asset.skill_id,
                    asset.user_id,
                    asset.display_name,
                    asset.installed_from_market_id,
                    asset.created_at.isoformat(),
                ),
            )

    def get_user_skill_assets(self, user_id: str) -> List[UserSkillAsset]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from user_skill_assets where user_id=?", (user_id,)
            ).fetchall()
            assets = []
            for row in rows:
                d = dict(row)
                assets.append(UserSkillAsset(**d))
            return assets

    def get_user_skill_asset(
        self, asset_id: str, user_id: str
    ) -> Optional[UserSkillAsset]:
        with self._connect() as conn:
            row = conn.execute(
                "select * from user_skill_assets where asset_id=? and user_id=?",
                (asset_id, user_id),
            ).fetchone()
            if not row:
                return None
            return UserSkillAsset(**dict(row))

    def delete_user_skill_asset(self, asset_id: str, user_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "delete from user_skill_assets where asset_id=? and user_id=?",
                (asset_id, user_id),
            )

    def update_user_skill_asset_name(
        self, asset_id: str, user_id: str, display_name: str
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "update user_skill_assets set display_name=? where asset_id=? and user_id=?",
                (display_name, asset_id, user_id),
            )

    # --- Second Level Skill Assets ---
    def save_second_level_skill_template(
        self, template: SecondLevelSkillTemplate
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into second_level_skill_templates(
                    second_level_skill_id, name, description, category, tags, source_run_id,
                    input_contract_summary, output_contract_summary, dependency_summary,
                    definition_summary, created_at, updated_at
                ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    template.second_level_skill_id,
                    template.name,
                    template.description,
                    template.category,
                    json.dumps(template.tags),
                    template.source_run_id,
                    json.dumps(template.input_contract_summary),
                    json.dumps(template.output_contract_summary),
                    json.dumps(template.dependency_summary),
                    json.dumps(template.definition_summary),
                    template.created_at.isoformat(),
                    template.updated_at.isoformat(),
                ),
            )

    def get_second_level_skill_template(
        self, second_level_skill_id: str
    ) -> Optional[SecondLevelSkillTemplate]:
        with self._connect() as conn:
            row = conn.execute(
                "select * from second_level_skill_templates where second_level_skill_id=?",
                (second_level_skill_id,),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["tags"] = json.loads(d["tags"])
            d["input_contract_summary"] = json.loads(d["input_contract_summary"])
            d["output_contract_summary"] = json.loads(d["output_contract_summary"])
            d["dependency_summary"] = json.loads(d["dependency_summary"])
            d["definition_summary"] = json.loads(d["definition_summary"])
            return SecondLevelSkillTemplate(**d)

    def save_second_level_skill_asset(self, asset: SecondLevelSkillAsset) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into second_level_skill_assets(
                    asset_id, second_level_skill_id, user_id, display_name, status,
                    installed_from_market_id, created_at
                ) values (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    asset.asset_id,
                    asset.second_level_skill_id,
                    asset.user_id,
                    asset.display_name,
                    asset.status,
                    asset.installed_from_market_id,
                    asset.created_at.isoformat(),
                ),
            )

    def get_second_level_skill_assets(
        self, user_id: str
    ) -> List[SecondLevelSkillAsset]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from second_level_skill_assets where user_id=?", (user_id,)
            ).fetchall()
            assets = []
            for row in rows:
                d = dict(row)
                assets.append(SecondLevelSkillAsset(**d))
            return assets

    def get_second_level_skill_asset(
        self, asset_id: str, user_id: str
    ) -> Optional[SecondLevelSkillAsset]:
        with self._connect() as conn:
            row = conn.execute(
                "select * from second_level_skill_assets where asset_id=? and user_id=?",
                (asset_id, user_id),
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            return SecondLevelSkillAsset(**d)

    def delete_second_level_skill_asset(self, asset_id: str, user_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "delete from second_level_skill_assets where asset_id=? and user_id=?",
                (asset_id, user_id),
            )

    def update_second_level_skill_asset_name(
        self, asset_id: str, user_id: str, display_name: str
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "update second_level_skill_assets set display_name=? where asset_id=? and user_id=?",
                (display_name, asset_id, user_id),
            )

    # --- Market ---
    def publish_market_item(self, item: MarketItem) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "insert into market_items(market_id, item_type, source_second_level_skill_id, source_skill_id, name, description, category, tags, publisher, published_at, status, metadata_json) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    item.market_id,
                    item.item_type,
                    item.source_second_level_skill_id,
                    item.source_skill_id,
                    item.name,
                    item.description,
                    item.category,
                    json.dumps(item.tags),
                    item.publisher,
                    item.published_at.isoformat(),
                    item.status,
                    json.dumps(item.metadata_json),
                ),
            )

    def get_market_items(self) -> List[MarketItem]:
        with self._connect() as conn:
            rows = conn.execute("select * from market_items").fetchall()
            items = []
            for row in rows:
                d = dict(row)
                d["tags"] = json.loads(d["tags"])
                d["metadata_json"] = json.loads(d["metadata_json"])
                items.append(MarketItem(**d))
            return items

    def get_market_item(self, market_id: str) -> Optional[MarketItem]:
        with self._connect() as conn:
            row = conn.execute(
                "select * from market_items where market_id=?", (market_id,)
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["tags"] = json.loads(d["tags"])
            d["metadata_json"] = json.loads(d["metadata_json"])
            return MarketItem(**d)

    # --- Jobs ---
    def save_background_job(self, job: BackgroundJob) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "insert into background_jobs(job_id, template_id, user_id, name, schedule_type, schedule_config_json, status, last_run_at, next_run_at, created_at, updated_at) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    job.job_id,
                    job.template_id,
                    job.user_id,
                    job.name,
                    job.schedule_type,
                    json.dumps(job.schedule_config_json),
                    job.status,
                    job.last_run_at.isoformat() if job.last_run_at else None,
                    job.next_run_at.isoformat() if job.next_run_at else None,
                    job.created_at.isoformat(),
                    job.updated_at.isoformat(),
                ),
            )

    def get_background_jobs(self, user_id: str) -> List[BackgroundJob]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from background_jobs where user_id=?", (user_id,)
            ).fetchall()
            jobs = []
            for row in rows:
                d = dict(row)
                d["schedule_config_json"] = json.loads(d["schedule_config_json"])
                jobs.append(BackgroundJob(**d))
            return jobs

    def get_background_job(self, job_id: str) -> Optional[BackgroundJob]:
        with self._connect() as conn:
            row = conn.execute(
                "select * from background_jobs where job_id=?", (job_id,)
            ).fetchone()
            if not row:
                return None
            d = dict(row)
            d["schedule_config_json"] = json.loads(d["schedule_config_json"])
            if d.get("last_run_at"):
                d["last_run_at"] = datetime.fromisoformat(
                    d["last_run_at"].replace("Z", "+00:00")
                )
            if d.get("next_run_at"):
                d["next_run_at"] = datetime.fromisoformat(
                    d["next_run_at"].replace("Z", "+00:00")
                )
            return BackgroundJob(**d)

    def update_background_job_status(self, job_id: str, status: str) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                "update background_jobs set status=?, updated_at=? where job_id=?",
                (status, now, job_id),
            )

    def get_all_active_background_jobs(self) -> List[BackgroundJob]:
        with self._connect() as conn:
            rows = conn.execute(
                "select * from background_jobs where status='running' or status='pending'"
            ).fetchall()
            jobs = []
            for row in rows:
                d = dict(row)
                d["schedule_config_json"] = json.loads(d["schedule_config_json"])
                if d.get("last_run_at"):
                    d["last_run_at"] = datetime.fromisoformat(
                        d["last_run_at"].replace("Z", "+00:00")
                    )
                if d.get("next_run_at"):
                    d["next_run_at"] = datetime.fromisoformat(
                        d["next_run_at"].replace("Z", "+00:00")
                    )
                jobs.append(BackgroundJob(**d))
            return jobs

    def update_background_job_run_info(
        self, job_id: str, last_run_at: datetime, next_run_at: datetime
    ) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                "update background_jobs set last_run_at=?, next_run_at=?, updated_at=? where job_id=?",
                (last_run_at.isoformat(), next_run_at.isoformat(), now, job_id),
            )

    # --- Audit / Tasks ---
    def get_all_tasks(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "select task_id, status, created_at, updated_at, workflow_id, error from workflow_tasks order by created_at desc limit ?",
                (limit,),
            ).fetchall()
            return [dict(r) for r in rows]


workflow_store = WorkflowStore()
