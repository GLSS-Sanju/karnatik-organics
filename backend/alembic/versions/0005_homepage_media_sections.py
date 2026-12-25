"""Add home_banners, ticker_items, home_videos, homepage settings columns, and homepage.manage RBAC permission.

Revision ID: 0005_homepage_sections
Revises: 0004_invest_otp_offer
Create Date: 2026-12-24
"""

import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005_homepage_sections"
down_revision: Union[str, None] = "0004_invest_otp_offer"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _add_column_if_missing(inspector: sa.Inspector, table: str, column: sa.Column) -> None:
    cols = {c["name"] for c in inspector.get_columns(table)}
    if column.name not in cols:
        op.add_column(table, column)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # 1. Store Settings: homepage section visibility & slider/ticker/video controls
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_banners_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_banner_autoplay_seconds", sa.Integer(), nullable=False, server_default="5"),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_banner_show_arrows", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_banner_show_dots", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_ticker_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_ticker_direction", sa.String(length=10), nullable=False, server_default="rtl"),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_ticker_speed_seconds", sa.Integer(), nullable=False, server_default="28"),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_ticker_separator", sa.String(length=12), nullable=False, server_default="•"),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_videos_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_video_visible_count", sa.Integer(), nullable=False, server_default="5"),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("home_video_autoplay_seconds", sa.Integer(), nullable=False, server_default="6"),
    )

    # 2. home_banners table
    if not inspector.has_table("home_banners"):
        op.create_table(
            "home_banners",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("title", sa.String(length=160), nullable=False, server_default=""),
            sa.Column("heading", sa.String(length=200), nullable=True),
            sa.Column("subtext", sa.String(length=400), nullable=True),
            sa.Column("button_label", sa.String(length=80), nullable=True),
            sa.Column("button_link", sa.String(length=500), nullable=True),
            sa.Column("desktop_image_path", sa.String(length=500), nullable=False),
            sa.Column("mobile_image_path", sa.String(length=500), nullable=True),
            sa.Column("alt_text", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_home_banners_active_order", "home_banners", ["is_active", "display_order"])

    # 3. ticker_items table
    if not inspector.has_table("ticker_items"):
        op.create_table(
            "ticker_items",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("item_type", sa.String(length=20), nullable=False, server_default="text"),
            sa.Column("label", sa.String(length=200), nullable=False, server_default=""),
            sa.Column("link_url", sa.String(length=500), nullable=True),
            sa.Column(
                "product_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("products.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column(
                "coupon_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("coupons.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("starts_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ends_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "item_type IN ('text', 'product', 'offer', 'coupon')",
                name="ck_ticker_items_type",
            ),
        )
        op.create_index("ix_ticker_items_active_order", "ticker_items", ["is_active", "display_order"])

    # 4. home_videos table
    if not inspector.has_table("home_videos"):
        op.create_table(
            "home_videos",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column(
                "product_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("products.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("source_path", sa.String(length=500), nullable=True),
            sa.Column("webm_path", sa.String(length=500), nullable=True),
            sa.Column("mp4_path", sa.String(length=500), nullable=True),
            sa.Column("poster_path", sa.String(length=500), nullable=True),
            sa.Column("custom_poster", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("duration_seconds", sa.Float(), nullable=True),
            sa.Column("processing_status", sa.String(length=20), nullable=False, server_default="uploading"),
            sa.Column("processing_error", sa.String(length=500), nullable=True),
            sa.Column("display_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint(
                "processing_status IN ('uploading', 'converting', 'ready', 'failed')",
                name="ck_home_videos_status",
            ),
        )
        op.create_index(
            "ix_home_videos_active_status_order",
            "home_videos",
            ["is_active", "processing_status", "display_order"],
        )

    # 5. Backfill homepage.manage permission for super_admin and store_manager
    perm_row = bind.execute(
        sa.text("SELECT id FROM permissions WHERE code = 'homepage.manage'")
    ).fetchone()
    if not perm_row:
        new_uuid = uuid.uuid4()
        # PostgreSQL uses native UUID; MySQL/SQLite SQLAlchemy Uuid(as_uuid=True) uses CHAR(32) hex
        perm_val = new_uuid if bind.dialect.name == "postgresql" else new_uuid.hex
        bind.execute(
            sa.text("INSERT INTO permissions (id, code, description) VALUES (:id, :code, :desc)"),
            {
                "id": perm_val,
                "code": "homepage.manage",
                "desc": "Manage homepage banner slider, scrolling ticker, video row, and section visibility",
            },
        )
    else:
        perm_val = perm_row[0]

    for role_name in ("super_admin", "store_manager"):
        role_row = bind.execute(
            sa.text("SELECT id FROM roles WHERE name = :rname"),
            {"rname": role_name},
        ).fetchone()
        if not role_row:
            continue
        exists = bind.execute(
            sa.text(
                "SELECT 1 FROM role_permissions WHERE role_id = :rid AND permission_id = :pid"
            ),
            {"rid": role_row[0], "pid": perm_val},
        ).fetchone()
        if not exists:
            bind.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id, permission_id) VALUES (:rid, :pid)"
                ),
                {"rid": role_row[0], "pid": perm_val},
            )


def downgrade() -> None:
    bind = op.get_bind()
    perm_row = bind.execute(
        sa.text("SELECT id FROM permissions WHERE code = 'homepage.manage'")
    ).fetchone()
    if perm_row:
        bind.execute(
            sa.text("DELETE FROM role_permissions WHERE permission_id = :pid"),
            {"pid": perm_row[0]},
        )
        bind.execute(
            sa.text("DELETE FROM permissions WHERE id = :pid"),
            {"pid": perm_row[0]},
        )

    op.drop_table("home_videos")
    op.drop_table("ticker_items")
    op.drop_table("home_banners")

    for col in (
        "home_video_autoplay_seconds",
        "home_video_visible_count",
        "home_videos_enabled",
        "home_ticker_separator",
        "home_ticker_speed_seconds",
        "home_ticker_direction",
        "home_ticker_enabled",
        "home_banner_show_dots",
        "home_banner_show_arrows",
        "home_banner_autoplay_seconds",
        "home_banners_enabled",
    ):
        op.drop_column("store_settings", col)
