"""Add per-admin custom_permissions JSON column and ingredient_entries table.

Revision ID: 0014_custom_perms_ingredients
Revises: 0013_username_story_rzp_sr
Create Date: 2026-12-27
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0014_custom_perms_ingredients"
down_revision: Union[str, None] = "0013_username_story_rzp_sr"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _cols(inspector, table: str) -> set[str]:
    return {c["name"] for c in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("admin_users"):
        ac = _cols(inspector, "admin_users")
        if "custom_permissions" not in ac:
            op.add_column("admin_users", sa.Column("custom_permissions", sa.JSON(), nullable=True))

    if not inspector.has_table("ingredient_entries"):
        op.create_table(
            "ingredient_entries",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("subtitle", sa.String(length=160), nullable=True),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("benefits", sa.Text(), nullable=True),
            sa.Column(
                "product_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("products.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index(
            "ix_ingredient_entries_order_active",
            "ingredient_entries",
            ["is_active", "display_order"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("ingredient_entries"):
        op.drop_index("ix_ingredient_entries_order_active", table_name="ingredient_entries")
        op.drop_table("ingredient_entries")

    if inspector.has_table("admin_users"):
        ac = _cols(inspector, "admin_users")
        if "custom_permissions" in ac:
            op.drop_column("admin_users", "custom_permissions")
