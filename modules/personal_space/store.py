from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from shared.config.backend_config import WORKSPACE_ROOT
from shared.schemas.personal_space import (
    PersonalAssetStatus,
    PersonalSpaceSecondLevelSkillAsset,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PersonalSpaceStore:
    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = db_path or WORKSPACE_ROOT / "personal_space.db"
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
                create table if not exists personal_second_level_skill_assets (
                    asset_id text primary key,
                    user_id text not null,
                    display_name text not null,
                    description text not null,
                    tags_json text not null,
                    status text not null,
                    source_second_level_skill_id text not null,
                    source_run_id text,
                    assembly_run_id text,
                    default_inputs_json text not null default '{}',
                    last_successful_inputs_json text not null default '{}',
                    created_at text not null,
                    updated_at text not null
                )
                """
            )
            self._ensure_column(
                conn,
                "personal_second_level_skill_assets",
                "default_inputs_json",
                "text not null default '{}'",
            )
            self._ensure_column(
                conn,
                "personal_second_level_skill_assets",
                "last_successful_inputs_json",
                "text not null default '{}'",
            )
            conn.execute(
                """
                create index if not exists idx_personal_second_level_assets_user
                on personal_second_level_skill_assets(user_id, status, updated_at)
                """
            )

    @staticmethod
    def _ensure_column(
        conn: sqlite3.Connection, table_name: str, column_name: str, definition: str
    ) -> None:
        columns = {
            row["name"]
            for row in conn.execute(f"pragma table_info({table_name})").fetchall()
        }
        if column_name not in columns:
            conn.execute(f"alter table {table_name} add column {column_name} {definition}")

    def save(self, asset: PersonalSpaceSecondLevelSkillAsset) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                insert into personal_second_level_skill_assets(
                    asset_id, user_id, display_name, description, tags_json, status,
                    source_second_level_skill_id, source_run_id, assembly_run_id,
                    default_inputs_json, last_successful_inputs_json, created_at, updated_at
                )
                values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    asset.asset_id,
                    asset.user_id,
                    asset.display_name,
                    asset.description,
                    json.dumps(asset.tags, ensure_ascii=False),
                    asset.status.value,
                    asset.source_second_level_skill_id,
                    asset.source_run_id,
                    asset.assembly_run_id,
                    json.dumps(asset.default_inputs, ensure_ascii=False),
                    json.dumps(asset.last_successful_inputs, ensure_ascii=False),
                    asset.created_at.isoformat(),
                    asset.updated_at.isoformat(),
                ),
            )

    def list_by_user(self, user_id: str) -> list[PersonalSpaceSecondLevelSkillAsset]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                select * from personal_second_level_skill_assets
                where user_id=?
                order by updated_at desc, created_at desc
                """,
                (user_id,),
            ).fetchall()
        return [self._from_row(row) for row in rows]

    def get(
        self, asset_id: str, user_id: str
    ) -> Optional[PersonalSpaceSecondLevelSkillAsset]:
        with self._connect() as conn:
            row = conn.execute(
                """
                select * from personal_second_level_skill_assets
                where asset_id=? and user_id=?
                """,
                (asset_id, user_id),
            ).fetchone()
        return self._from_row(row) if row else None

    def update(
        self,
        asset_id: str,
        user_id: str,
        *,
        display_name: Optional[str] = None,
        description: Optional[str] = None,
        tags: Optional[list[str]] = None,
    ) -> Optional[PersonalSpaceSecondLevelSkillAsset]:
        asset = self.get(asset_id, user_id)
        if asset is None:
            return None
        updated = asset.model_copy(
            update={
                "display_name": display_name if display_name is not None else asset.display_name,
                "description": description if description is not None else asset.description,
                "tags": tags if tags is not None else asset.tags,
                "updated_at": utc_now(),
            }
        )
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                update personal_second_level_skill_assets
                set display_name=?, description=?, tags_json=?, updated_at=?
                where asset_id=? and user_id=?
                """,
                (
                    updated.display_name,
                    updated.description,
                    json.dumps(updated.tags, ensure_ascii=False),
                    updated.updated_at.isoformat(),
                    asset_id,
                    user_id,
                ),
            )
        return updated

    def disable(
        self, asset_id: str, user_id: str
    ) -> Optional[PersonalSpaceSecondLevelSkillAsset]:
        asset = self.get(asset_id, user_id)
        if asset is None:
            return None
        updated = asset.model_copy(
            update={
                "status": PersonalAssetStatus.DISABLED,
                "updated_at": utc_now(),
            }
        )
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                update personal_second_level_skill_assets
                set status=?, updated_at=?
                where asset_id=? and user_id=?
                """,
                (
                    updated.status.value,
                    updated.updated_at.isoformat(),
                    asset_id,
                    user_id,
                ),
            )
        return updated

    def delete(self, asset_id: str, user_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cursor = conn.execute(
                """
                delete from personal_second_level_skill_assets
                where asset_id=? and user_id=?
                """,
                (asset_id, user_id),
            )
        return cursor.rowcount > 0

    def _from_row(self, row: sqlite3.Row) -> PersonalSpaceSecondLevelSkillAsset:
        payload = dict(row)
        payload["tags"] = json.loads(payload.pop("tags_json") or "[]")
        payload["default_inputs"] = json.loads(payload.pop("default_inputs_json", "{}") or "{}")
        payload["last_successful_inputs"] = json.loads(
            payload.pop("last_successful_inputs_json", "{}") or "{}"
        )
        payload["created_at"] = datetime.fromisoformat(payload["created_at"])
        payload["updated_at"] = datetime.fromisoformat(payload["updated_at"])
        return PersonalSpaceSecondLevelSkillAsset(**payload)
