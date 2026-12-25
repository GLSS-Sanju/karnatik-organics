"""Add festival_themes table for seasonal storefront themes and lightweight effects.

Revision ID: 0008_festival_themes
Revises: 0007_product_videos
Create Date: 2026-12-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0008_festival_themes"
down_revision: Union[str, None] = "0007_product_videos"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("festival_themes"):
        op.create_table(
            "festival_themes",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("slug", sa.String(length=80), nullable=False, unique=True),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("greeting_text", sa.String(length=240), nullable=False, server_default=""),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("primary_color", sa.String(length=7), nullable=False, server_default="#183D27"),
            sa.Column("accent_color", sa.String(length=7), nullable=False, server_default="#C6A65B"),
            sa.Column("surface_tint", sa.String(length=7), nullable=False, server_default="#F8F5EB"),
            sa.Column("banner_bg_color", sa.String(length=7), nullable=False, server_default="#183D27"),
            sa.Column("banner_text_color", sa.String(length=7), nullable=False, server_default="#FFFDF6"),
            sa.Column("effect_type", sa.String(length=30), nullable=False, server_default="none"),
            sa.Column("effect_intensity", sa.String(length=12), nullable=False, server_default="medium"),
            sa.Column("snow_pile_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("corner_art", sa.String(length=30), nullable=False, server_default="none"),
            sa.Column("banner_image_path", sa.String(length=500), nullable=True),
            sa.Column("offer_label", sa.String(length=80), nullable=True),
            sa.Column("offer_link", sa.String(length=500), nullable=True),
            sa.Column("is_builtin", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "effect_type IN ("
                "'none', 'snow', 'diyas_sparkles', 'petals', 'colors_holi', "
                "'sugarcane_kolam', 'kites', 'tricolor', 'crescents_stars', 'lanterns'"
                ")",
                name="ck_festival_themes_effect_type",
            ),
            sa.CheckConstraint(
                "effect_intensity IN ('low', 'medium', 'high')",
                name="ck_festival_themes_intensity",
            ),
            sa.CheckConstraint(
                "corner_art IN ("
                "'none', 'kolam', 'diya', 'holly', 'tricolor_ribbon', "
                "'marigold', 'crescent', 'lotus', 'sugarcane', 'bell'"
                ")",
                name="ck_festival_themes_corner_art",
            ),
        )
        op.create_index(
            "ix_festival_themes_active_priority",
            "festival_themes",
            ["is_active", "priority", "starts_at", "ends_at"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("festival_themes"):
        op.drop_table("festival_themes")
