"""Upgrade blind-index/token hashes to SHA-512 and add CRM, stock holds, coupons, wishlist, tracking, and admin notifications.

Revision ID: 0003_sha512_crm_coupons
Revises: 0002_crypto_credentials_pii
Create Date: 2026-12-16
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.security import decrypt_pii, hash_lookup_key

revision: str = "0003_sha512_crm_coupons"
down_revision: Union[str, None] = "0002_crypto_credentials_pii"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _add_column_if_missing(inspector: sa.Inspector, table: str, column: sa.Column) -> None:
    cols = {c["name"] for c in inspector.get_columns(table)}
    if column.name not in cols:
        op.add_column(table, column)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # 1. Widen hash columns from 64 chars (SHA-256) to 128 chars (SHA-512)
    op.alter_column(
        "users",
        "email_hash",
        existing_type=sa.String(length=64),
        type_=sa.String(length=128),
        existing_nullable=False,
        nullable=False,
    )
    op.alter_column(
        "customer_profiles",
        "mobile_hash",
        existing_type=sa.String(length=64),
        type_=sa.String(length=128),
        existing_nullable=True,
        nullable=True,
    )
    op.alter_column(
        "newsletter_subscribers",
        "email_hash",
        existing_type=sa.String(length=64),
        type_=sa.String(length=128),
        existing_nullable=False,
        nullable=False,
    )
    op.alter_column(
        "user_sessions",
        "token_hash",
        existing_type=sa.String(length=64),
        type_=sa.String(length=128),
        existing_nullable=False,
        nullable=False,
    )
    op.alter_column(
        "password_reset_tokens",
        "token_hash",
        existing_type=sa.String(length=64),
        type_=sa.String(length=128),
        existing_nullable=False,
        nullable=False,
    )

    # Recompute blind-index hashes in HMAC-SHA512
    for uid, raw_email in bind.execute(sa.text("SELECT id, email FROM users")).all():
        plain = decrypt_pii(raw_email) or ""
        bind.execute(
            sa.text("UPDATE users SET email_hash = :eh WHERE id = :id"),
            {"eh": hash_lookup_key(plain, purpose="email"), "id": uid},
        )
    for cpid, raw_mob in bind.execute(sa.text("SELECT id, mobile_number FROM customer_profiles")).all():
        plain = decrypt_pii(raw_mob) or ""
        bind.execute(
            sa.text("UPDATE customer_profiles SET mobile_hash = :mh WHERE id = :id"),
            {"mh": hash_lookup_key(plain, purpose="mobile"), "id": cpid},
        )
    for nsid, raw_email in bind.execute(sa.text("SELECT id, email FROM newsletter_subscribers")).all():
        plain = decrypt_pii(raw_email) or ""
        bind.execute(
            sa.text("UPDATE newsletter_subscribers SET email_hash = :eh WHERE id = :id"),
            {"eh": hash_lookup_key(plain, purpose="newsletter"), "id": nsid},
        )

    # Active sessions issued under SHA-256 tokens are cleared cleanly on SHA-512 cutover
    bind.execute(sa.text("DELETE FROM user_sessions"))
    bind.execute(sa.text("DELETE FROM password_reset_tokens"))

    # 2. Admin username & SHA-512 username_hash
    _add_column_if_missing(inspector, "admin_users", sa.Column("username", sa.Text(), nullable=True))
    _add_column_if_missing(
        inspector, "admin_users", sa.Column("username_hash", sa.String(length=128), nullable=True)
    )
    existing_admin_idx = {idx["name"] for idx in inspector.get_indexes("admin_users")}
    if "ix_admin_users_username_hash" not in existing_admin_idx:
        op.create_index("ix_admin_users_username_hash", "admin_users", ["username_hash"], unique=True)

    # 3. Product discount & cost fields for P&L
    _add_column_if_missing(
        inspector,
        "products",
        sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
    )
    _add_column_if_missing(
        inspector,
        "products",
        sa.Column("cost_price_inr", sa.Numeric(10, 2), nullable=False, server_default="0.00"),
    )

    # 4. Order tracking, delivery date, coupons & GPS fields
    _add_column_if_missing(
        inspector, "orders", sa.Column("discount_inr", sa.Numeric(10, 2), nullable=False, server_default="0.00")
    )
    _add_column_if_missing(inspector, "orders", sa.Column("coupon_code", sa.String(length=40), nullable=True))
    _add_column_if_missing(
        inspector, "orders", sa.Column("coupon_discount_percent", sa.Numeric(5, 2), nullable=True)
    )
    _add_column_if_missing(inspector, "orders", sa.Column("tracking_stage", sa.String(length=60), nullable=True))
    _add_column_if_missing(
        inspector, "orders", sa.Column("tracking_location", sa.String(length=200), nullable=True)
    )
    _add_column_if_missing(
        inspector, "orders", sa.Column("expected_delivery_date", sa.DateTime(timezone=True), nullable=True)
    )
    _add_column_if_missing(
        inspector, "orders", sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True)
    )
    _add_column_if_missing(
        inspector, "orders", sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True)
    )
    _add_column_if_missing(
        inspector, "orders", sa.Column("gps_latitude", sa.Numeric(10, 7), nullable=True)
    )
    _add_column_if_missing(
        inspector, "orders", sa.Column("gps_longitude", sa.Numeric(10, 7), nullable=True)
    )
    _add_column_if_missing(
        inspector,
        "orders",
        sa.Column("gps_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )

    _add_column_if_missing(
        inspector,
        "order_items",
        sa.Column("original_unit_price_inr", sa.Numeric(10, 2), nullable=True),
    )
    _add_column_if_missing(
        inspector,
        "order_items",
        sa.Column("unit_cost_inr", sa.Numeric(10, 2), nullable=False, server_default="0.00"),
    )
    _add_column_if_missing(
        inspector, "order_status_history", sa.Column("location", sa.String(length=200), nullable=True)
    )

    # 5. Store settings additions
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("reservation_hold_minutes", sa.Integer(), nullable=False, server_default="15"),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("crm_reminder_min_days", sa.Integer(), nullable=False, server_default="10"),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("crm_reminder_max_days", sa.Integer(), nullable=False, server_default="25"),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("ntfy_topic_url", sa.String(length=300), nullable=False, server_default=""),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("promo_banner_enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("promo_banner_text", sa.String(length=255), nullable=False, server_default=""),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column(
            "support_hours",
            sa.String(length=120),
            nullable=False,
            server_default="Mon-Sat, 9:30 AM - 6:30 PM IST",
        ),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("support_notes", sa.String(length=500), nullable=False, server_default=""),
    )

    # 6. New tables: wishlist_items, inventory_reservations, coupons, coupon_redemptions,
    #    customer_payment_preferences, admin_notifications, customer_notifications, crm_followups
    if not inspector.has_table("wishlist_items"):
        op.create_table(
            "wishlist_items",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("product_id", sa.Uuid(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", "product_id", name="uq_wishlist_user_product"),
        )
        op.create_index("ix_wishlist_user_id", "wishlist_items", ["user_id"])

    if not inspector.has_table("inventory_reservations"):
        op.create_table(
            "inventory_reservations",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("product_id", sa.Uuid(as_uuid=True), sa.ForeignKey("products.id", ondelete="CASCADE"), nullable=False),
            sa.Column("quantity", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("quantity > 0", name="ck_inv_res_qty_pos"),
            sa.CheckConstraint("status IN ('active', 'converted', 'released', 'expired')", name="ck_inv_res_status_valid"),
        )
        op.create_index("ix_inv_res_product_status_exp", "inventory_reservations", ["product_id", "status", "expires_at"])
        op.create_index("ix_inv_res_user_id", "inventory_reservations", ["user_id"])

    if not inspector.has_table("coupons"):
        op.create_table(
            "coupons",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("code", sa.String(length=40), nullable=False, unique=True),
            sa.Column("description", sa.String(length=255), nullable=False, server_default=""),
            sa.Column("discount_mode", sa.String(length=20), nullable=False, server_default="fixed"),
            sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False, server_default="10.00"),
            sa.Column("lucky_min_percent", sa.Numeric(5, 2), nullable=False, server_default="10.00"),
            sa.Column("lucky_max_percent", sa.Numeric(5, 2), nullable=False, server_default="15.00"),
            sa.Column("min_order_inr", sa.Numeric(10, 2), nullable=False, server_default="0.00"),
            sa.Column("max_redemptions", sa.Integer(), nullable=True),
            sa.Column("redemptions_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("single_use_per_user", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("is_promoted", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("valid_from", sa.DateTime(timezone=True), nullable=False),
            sa.Column("valid_until", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("discount_mode IN ('fixed', 'lucky_range')", name="ck_coupons_mode_valid"),
        )
        op.create_index("ix_coupons_code", "coupons", ["code"], unique=True)

    if not inspector.has_table("coupon_redemptions"):
        op.create_table(
            "coupon_redemptions",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("coupon_id", sa.Uuid(as_uuid=True), sa.ForeignKey("coupons.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("order_id", sa.Uuid(as_uuid=True), sa.ForeignKey("orders.id", ondelete="SET NULL"), nullable=True),
            sa.Column("applied_percent", sa.Numeric(5, 2), nullable=False),
            sa.Column("discount_inr", sa.Numeric(10, 2), nullable=False),
            sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_coupon_redemptions_coupon_user", "coupon_redemptions", ["coupon_id", "user_id"])

    if not inspector.has_table("customer_payment_preferences"):
        op.create_table(
            "customer_payment_preferences",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("preferred_method", sa.String(length=30), nullable=False, server_default="cod"),
            sa.Column("saved_upi_vpa", sa.Text(), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )

    if not inspector.has_table("admin_notifications"):
        op.create_table(
            "admin_notifications",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("order_id", sa.Uuid(as_uuid=True), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=True),
            sa.Column("notification_type", sa.String(length=40), nullable=False),
            sa.Column("title", sa.String(length=180), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("customer_name", sa.Text(), nullable=True),
            sa.Column("customer_mobile", sa.Text(), nullable=True),
            sa.Column("soap_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("items_summary", sa.String(length=500), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_admin_notifications_is_read", "admin_notifications", ["is_read"])
        op.create_index("ix_admin_notifications_created_at", "admin_notifications", ["created_at"])

    if not inspector.has_table("customer_notifications"):
        op.create_table(
            "customer_notifications",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("order_id", sa.Uuid(as_uuid=True), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=True),
            sa.Column("title", sa.String(length=180), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_customer_notifications_user_id", "customer_notifications", ["user_id"])

    if not inspector.has_table("crm_followups"):
        op.create_table(
            "crm_followups",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("order_id", sa.Uuid(as_uuid=True), sa.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, unique=True),
            sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("customer_name", sa.Text(), nullable=False),
            sa.Column("customer_mobile", sa.Text(), nullable=False),
            sa.Column("soaps_summary", sa.String(length=500), nullable=False),
            sa.Column("total_soaps", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("reminder_1_due_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("reminder_2_due_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("reminder_1_notified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("reminder_2_notified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("admin_notes", sa.String(length=500), nullable=True),
            sa.Column("last_contacted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("status IN ('pending', 'contacted', 'completed', 'dismissed')", name="ck_crm_followups_status"),
        )
        op.create_index("ix_crm_followups_due_1", "crm_followups", ["reminder_1_due_at"])
        op.create_index("ix_crm_followups_due_2", "crm_followups", ["reminder_2_due_at"])


def downgrade() -> None:
    op.drop_table("crm_followups")
    op.drop_table("customer_notifications")
    op.drop_table("admin_notifications")
    op.drop_table("customer_payment_preferences")
    op.drop_table("coupon_redemptions")
    op.drop_table("coupons")
    op.drop_table("inventory_reservations")
    op.drop_table("wishlist_items")
    op.drop_index("ix_admin_users_username_hash", table_name="admin_users")
    op.drop_column("admin_users", "username_hash")
    op.drop_column("admin_users", "username")
