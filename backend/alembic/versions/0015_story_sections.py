"""Add story_sections table for editable/addable Our Story blocks.

Revision ID: 0015_story_sections
Revises: 0014_custom_perms_ingredients
Create Date: 2026-12-27
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0015_story_sections"
down_revision: Union[str, None] = "0014_custom_perms_ingredients"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("story_sections"):
        op.create_table(
            "story_sections",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("tag", sa.String(length=80), nullable=True),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index(
            "ix_story_sections_order_active",
            "story_sections",
            ["is_active", "display_order"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("story_sections"):
        op.drop_index("ix_story_sections_order_active", table_name="story_sections")
        op.drop_table("story_sections")
