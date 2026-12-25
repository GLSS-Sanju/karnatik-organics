"""Add custom_pages table for Elementor-style admin page builder.

Revision ID: 0009_custom_pages
Revises: 0008_festival_themes
Create Date: 2026-12-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0009_custom_pages"
down_revision: Union[str, None] = "0008_festival_themes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("custom_pages"):
        op.create_table(
            "custom_pages",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("slug", sa.String(length=120), nullable=False, unique=True),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
            sa.Column("show_in_menu", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("menu_label", sa.String(length=60), nullable=True),
            sa.Column("menu_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("seo_title", sa.String(length=160), nullable=True),
            sa.Column("seo_description", sa.String(length=320), nullable=True),
            sa.Column("draft_blocks_json", sa.Text(), nullable=False),
            sa.Column("published_blocks_json", sa.Text(), nullable=True),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "status IN ('draft', 'published')",
                name="ck_custom_pages_status",
            ),
        )
        op.create_index(
            "ix_custom_pages_status_menu_order",
            "custom_pages",
            ["status", "show_in_menu", "menu_order"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("custom_pages"):
        op.drop_table("custom_pages")
