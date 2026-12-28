"""Add backup_runs table and store_settings monthly backup columns.

Revision ID: 0016_db_backups
Revises: 0015_story_sections
Create Date: 2026-12-28
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0016_db_backups"
down_revision: Union[str, None] = "0015_story_sections"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("backup_runs"):
        op.create_table(
            "backup_runs",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("trigger_type", sa.String(length=20), nullable=False, server_default="manual"),
            sa.Column("engine", sa.String(length=24), nullable=False, server_default="sqlite"),
            sa.Column("filename", sa.String(length=180), nullable=False, unique=True),
            sa.Column("file_size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
            sa.Column("sha256_checksum", sa.String(length=64), nullable=False, server_default=""),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="completed"),
            sa.Column("email_sent", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("email_recipient", sa.Text(), nullable=True),
            sa.Column("email_note", sa.String(length=255), nullable=True),
            sa.Column("error_message", sa.String(length=500), nullable=True),
            sa.Column(
                "created_by_user_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_backup_runs_created_at", "backup_runs", ["created_at"])
        op.create_index(
            "ix_backup_runs_trigger_status", "backup_runs", ["trigger_type", "status"]
        )

    existing_cols = {c["name"] for c in inspector.get_columns("store_settings")}
    with op.batch_alter_table("store_settings") as batch_op:
        if "backup_enabled" not in existing_cols:
            batch_op.add_column(
                sa.Column("backup_enabled", sa.Boolean(), nullable=False, server_default=sa.false())
            )
        if "backup_day_of_month" not in existing_cols:
            batch_op.add_column(
                sa.Column("backup_day_of_month", sa.Integer(), nullable=False, server_default="1")
            )
        if "backup_recipient_email" not in existing_cols:
            batch_op.add_column(
                sa.Column(
                    "backup_recipient_email",
                    sa.String(length=255),
                    nullable=False,
                    server_default="",
                )
            )
        if "backup_retention_count" not in existing_cols:
            batch_op.add_column(
                sa.Column("backup_retention_count", sa.Integer(), nullable=False, server_default="6")
            )
        if "backup_last_run_at" not in existing_cols:
            batch_op.add_column(
                sa.Column("backup_last_run_at", sa.DateTime(timezone=True), nullable=True)
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("store_settings"):
        existing_cols = {c["name"] for c in inspector.get_columns("store_settings")}
        with op.batch_alter_table("store_settings") as batch_op:
            for col in (
                "backup_last_run_at",
                "backup_retention_count",
                "backup_recipient_email",
                "backup_day_of_month",
                "backup_enabled",
            ):
                if col in existing_cols:
                    batch_op.drop_column(col)

    if inspector.has_table("backup_runs"):
        op.drop_index("ix_backup_runs_trigger_status", table_name="backup_runs")
        op.drop_index("ix_backup_runs_created_at", table_name="backup_runs")
        op.drop_table("backup_runs")
