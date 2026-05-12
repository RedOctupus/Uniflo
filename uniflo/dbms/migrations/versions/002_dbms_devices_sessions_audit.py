"""DBMS: sys_users profile columns, storage_devices, chat sessions/runs, audit logs.

Revision ID: 002_dbms
Revises: 001_dbms
Create Date: 2026-05-03

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002_dbms"
down_revision: Union[str, None] = "001_dbms"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("sys_users", sa.Column("email", sa.String(length=255), nullable=True))
    op.add_column("sys_users", sa.Column("nickname", sa.String(length=128), nullable=True))
    op.add_column(
        "sys_users",
        sa.Column("plan_tier", sa.String(length=16), server_default="free", nullable=False),
    )
    op.create_index("uq_sys_users_email", "sys_users", ["email"], unique=True)

    op.create_table(
        "storage_devices",
        sa.Column(
            "device_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("owner_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("device_type", sa.String(length=32), nullable=False),
        sa.Column("device_name", sa.String(length=128), nullable=False),
        sa.Column("mount_path", sa.Text(), nullable=False),
        sa.Column("is_shared", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["owner_user_id"], ["sys_users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("device_id"),
    )
    op.create_index("idx_storage_devices_owner", "storage_devices", ["owner_user_id"])

    op.create_table(
        "dbms_chat_sessions",
        sa.Column(
            "session_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.Text(), nullable=True),
        sa.Column("model", sa.String(length=256), nullable=True),
        sa.Column("external_session_key", sa.String(length=256), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["sys_users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("session_id"),
    )
    op.create_index(
        "uq_dbms_chat_sessions_user_ext",
        "dbms_chat_sessions",
        ["user_id", "external_session_key"],
        unique=True,
        postgresql_where=sa.text("external_session_key IS NOT NULL"),
    )
    op.create_index("idx_dbms_chat_sessions_user", "dbms_chat_sessions", ["user_id"])
    op.create_index("idx_dbms_chat_sessions_updated", "dbms_chat_sessions", ["updated_at"])

    op.create_table(
        "dbms_chat_runs",
        sa.Column("run_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("request_preview", sa.Text(), nullable=True),
        sa.Column("response_preview", sa.Text(), nullable=True),
        sa.Column("prompt_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completion_tokens", sa.Integer(), server_default="0", nullable=False),
        sa.Column("duration_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(length=32), server_default="success", nullable=False),
        sa.Column("source_run_id", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["session_id"], ["dbms_chat_sessions.session_id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["sys_users.user_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("run_id"),
        sa.UniqueConstraint("source_run_id", name="uq_dbms_chat_runs_source_run_id"),
    )
    op.create_index("idx_dbms_chat_runs_session", "dbms_chat_runs", ["session_id"])
    op.create_index("idx_dbms_chat_runs_user", "dbms_chat_runs", ["user_id"])

    op.create_table(
        "dbms_operation_logs",
        sa.Column("log_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("operation", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=True),
        sa.Column("target_id", sa.String(length=256), nullable=True),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("log_id"),
    )
    op.create_index("idx_dbms_operation_logs_created", "dbms_operation_logs", ["created_at"])
    op.create_index("idx_dbms_operation_logs_user", "dbms_operation_logs", ["user_id"])

    op.create_table(
        "dbms_resource_access_logs",
        sa.Column("log_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("resource_type", sa.String(length=64), nullable=False),
        sa.Column("resource_path", sa.Text(), nullable=False),
        sa.Column("access_action", sa.String(length=16), nullable=False),
        sa.Column("access_result", sa.String(length=32), nullable=False),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("log_id"),
    )
    op.create_index("idx_dbms_resource_access_created", "dbms_resource_access_logs", ["created_at"])


def downgrade() -> None:
    op.drop_index("idx_dbms_resource_access_created", table_name="dbms_resource_access_logs")
    op.drop_table("dbms_resource_access_logs")
    op.drop_index("idx_dbms_operation_logs_user", table_name="dbms_operation_logs")
    op.drop_index("idx_dbms_operation_logs_created", table_name="dbms_operation_logs")
    op.drop_table("dbms_operation_logs")
    op.drop_index("idx_dbms_chat_runs_user", table_name="dbms_chat_runs")
    op.drop_index("idx_dbms_chat_runs_session", table_name="dbms_chat_runs")
    op.drop_table("dbms_chat_runs")
    op.drop_index("idx_dbms_chat_sessions_updated", table_name="dbms_chat_sessions")
    op.drop_index("idx_dbms_chat_sessions_user", table_name="dbms_chat_sessions")
    op.drop_index("uq_dbms_chat_sessions_user_ext", table_name="dbms_chat_sessions")
    op.drop_table("dbms_chat_sessions")
    op.drop_index("idx_storage_devices_owner", table_name="storage_devices")
    op.drop_table("storage_devices")
    op.drop_index("uq_sys_users_email", table_name="sys_users")
    op.drop_column("sys_users", "plan_tier")
    op.drop_column("sys_users", "nickname")
    op.drop_column("sys_users", "email")
