"""DBMS initial sys_users and sys_login_logs.

Revision ID: 001_dbms
Revises:
Create Date: 2026-05-03

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "001_dbms"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# bcrypt hash for dev password ``admin123`` (12 rounds); change in production.
_ADMIN_BCRYPT = (
    "$2b$12$AHjSF6qBh7.AYMsbQHI7P.EkEt.p4bj1CWTiHREgrpgsOhOCDFg16"
)


def upgrade() -> None:
    op.create_table(
        "sys_users",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=32), server_default="admin", nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_ip", sa.String(length=45), nullable=True),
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
        sa.PrimaryKeyConstraint("user_id"),
        sa.UniqueConstraint("username"),
    )
    op.create_table(
        "sys_login_logs",
        sa.Column("log_id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("login_status", sa.String(length=16), nullable=False),
        sa.Column("fail_reason", sa.String(length=128), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column(
            "login_time",
            sa.DateTime(timezone=True),
            server_default=sa.text("NOW()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("log_id"),
    )
    op.create_index("idx_login_logs_username", "sys_login_logs", ["username"])
    op.create_index("idx_login_logs_login_time", "sys_login_logs", ["login_time"])

    op.execute(
        "INSERT INTO sys_users (username, password_hash, role, status) VALUES "
        f"('admin', '{_ADMIN_BCRYPT}', 'admin', 'active') ON CONFLICT (username) DO NOTHING"
    )


def downgrade() -> None:
    op.drop_index("idx_login_logs_login_time", table_name="sys_login_logs")
    op.drop_index("idx_login_logs_username", table_name="sys_login_logs")
    op.drop_table("sys_login_logs")
    op.drop_table("sys_users")
