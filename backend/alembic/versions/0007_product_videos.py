"""Add product_videos table for Amazon/Flipkart-style product photo and video gallery.

Revision ID: 0007_product_videos
Revises: 0006_perf_indexes
Create Date: 2026-12-25
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0007_product_videos"
down_revision: Union[str, None] = "0006_perf_indexes"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("product_videos"):
        op.create_table(
            "product_videos",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column(
                "product_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("products.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("label", sa.String(length=30), nullable=False, server_default="features"),
            sa.Column("source_path", sa.String(length=500), nullable=True),
            sa.Column("webm_path", sa.String(length=500), nullable=True),
            sa.Column("mp4_path", sa.String(length=500), nullable=True),
            sa.Column("poster_path", sa.String(length=500), nullable=True),
            sa.Column("custom_poster", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("duration_seconds", sa.Float(), nullable=True),
            sa.Column(
                "processing_status",
                sa.String(length=20),
                nullable=False,
                server_default="uploading",
            ),
            sa.Column("processing_error", sa.String(length=500), nullable=True),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "label IN ('features', 'packaging', 'how_its_made')",
                name="ck_product_videos_label",
            ),
            sa.CheckConstraint(
                "processing_status IN ('uploading', 'converting', 'ready', 'failed')",
                name="ck_product_videos_status",
            ),
        )
        op.create_index(
            "ix_product_videos_prod_status_order",
            "product_videos",
            ["product_id", "processing_status", "display_order"],
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("product_videos"):
        op.drop_table("product_videos")
