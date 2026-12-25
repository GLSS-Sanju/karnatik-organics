"""Add composite performance indexes for 100k-user scale on users, sessions, orders, and notifications.

Revision ID: 0006_perf_indexes
Revises: 0005_homepage_sections
Create Date: 2026-12-24
"""

from typing import List, Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0006_perf_indexes"
down_revision: Union[str, None] = "0005_homepage_sections"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_INDEXES = [
    ("ix_users_type_active_created", "users", ["user_type", "is_active", "created_at"]),
    (
        "ix_user_sessions_active_lookup",
        "user_sessions",
        ["user_id", "session_scope", "revoked_at", "expires_at"],
    ),
    ("ix_orders_status_created", "orders", ["status", "created_at"]),
    ("ix_orders_user_created", "orders", ["user_id", "created_at"]),
    ("ix_orders_assigned_delivery", "orders", ["assigned_delivery_user_id"]),
    ("ix_admin_notifications_read_created", "admin_notifications", ["is_read", "created_at"]),
]


def _create_index_if_missing(
    inspector: sa.Inspector, name: str, table: str, cols: List[str]
) -> None:
    if not inspector.has_table(table):
        return
    existing = {idx["name"] for idx in inspector.get_indexes(table)}
    if name not in existing:
        op.create_index(name, table, cols)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for name, table, cols in _INDEXES:
        _create_index_if_missing(inspector, name, table, cols)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for name, table, _cols in reversed(_INDEXES):
        if inspector.has_table(table):
            existing = {idx["name"] for idx in inspector.get_indexes(table)}
            if name in existing:
                op.drop_index(name, table_name=table)
