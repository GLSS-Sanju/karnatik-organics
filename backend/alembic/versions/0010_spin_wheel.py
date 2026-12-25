"""Add spin_wheel_config, spin_wheel_slices, and spin_wheel_entries tables.

Revision ID: 0010_spin_wheel
Revises: 0009_custom_pages
Create Date: 2026-12-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0010_spin_wheel"
down_revision: Union[str, None] = "0009_custom_pages"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table("spin_wheel_config"):
        op.create_table(
            "spin_wheel_config",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
            sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("title", sa.String(length=120), nullable=False, server_default="Spin & Win"),
            sa.Column(
                "subtitle",
                sa.String(length=240),
                nullable=False,
                server_default="Try your luck for exclusive rewards saved directly to your account!",
            ),
            sa.Column("max_spins_per_customer", sa.Integer(), nullable=False, server_default="3"),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("id = 1", name="ck_spin_wheel_config_singleton"),
        )

    if not inspector.has_table("spin_wheel_slices"):
        op.create_table(
            "spin_wheel_slices",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("label", sa.String(length=80), nullable=False),
            sa.Column("prize_type", sa.String(length=20), nullable=False, server_default="better_luck"),
            sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
            sa.Column("reward_note", sa.String(length=160), nullable=True),
            sa.Column("color_hex", sa.String(length=7), nullable=False, server_default="#183D27"),
            sa.Column("weight", sa.Integer(), nullable=False, server_default="10"),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "prize_type IN ('percent_off', 'free_item', 'better_luck')",
                name="ck_spin_wheel_slices_prize_type",
            ),
        )
        op.create_index("ix_spin_wheel_slices_order", "spin_wheel_slices", ["display_order"])

    if not inspector.has_table("spin_wheel_entries"):
        op.create_table(
            "spin_wheel_entries",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column(
                "user_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "slice_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("spin_wheel_slices.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("prize_label", sa.String(length=80), nullable=False),
            sa.Column("prize_type", sa.String(length=20), nullable=False),
            sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
            sa.Column("reward_note", sa.String(length=160), nullable=True),
            sa.Column("is_redeemed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index(
            "ix_spin_wheel_entries_user_created",
            "spin_wheel_entries",
            ["user_id", "created_at"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for tbl in ("spin_wheel_entries", "spin_wheel_slices", "spin_wheel_config"):
        if inspector.has_table(tbl):
            op.drop_table(tbl)
