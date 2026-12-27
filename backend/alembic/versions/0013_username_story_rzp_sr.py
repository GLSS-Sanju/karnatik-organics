"""Add customer username, editable Our Story fields, and Razorpay/Shiprocket order columns.

Revision ID: 0013_username_story_rzp_sr
Revises: 0012_gst_billing
Create Date: 2026-12-27
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0013_username_story_rzp_sr"
down_revision: Union[str, None] = "0012_gst_billing"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _cols(inspector, table: str) -> set[str]:
    return {c["name"] for c in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("customer_profiles"):
        cc = _cols(inspector, "customer_profiles")
        if "username" not in cc:
            op.add_column("customer_profiles", sa.Column("username", sa.Text(), nullable=True))
        if "username_hash" not in cc:
            op.add_column("customer_profiles", sa.Column("username_hash", sa.String(length=128), nullable=True))
            op.create_index("ix_customer_profiles_username_hash", "customer_profiles", ["username_hash"], unique=True)

    if inspector.has_table("store_settings"):
        sc = _cols(inspector, "store_settings")
        for name, ctype, nullable in [
            ("our_story_heading", sa.String(length=200), True),
            ("our_story_body", sa.Text(), True),
            ("our_story_mission", sa.Text(), True),
            ("our_story_vision", sa.Text(), True),
        ]:
            if name not in sc:
                op.add_column("store_settings", sa.Column(name, ctype, nullable=nullable))

    if inspector.has_table("orders"):
        oc = _cols(inspector, "orders")
        for name, ctype, nullable in [
            ("razorpay_order_id", sa.String(length=100), True),
            ("razorpay_payment_id", sa.String(length=100), True),
            ("razorpay_signature", sa.String(length=255), True),
            ("razorpay_refund_id", sa.String(length=100), True),
            ("shiprocket_order_id", sa.String(length=100), True),
            ("shiprocket_shipment_id", sa.String(length=100), True),
            ("shiprocket_awb_code", sa.String(length=100), True),
            ("shiprocket_courier_name", sa.String(length=120), True),
            ("shiprocket_tracking_status", sa.String(length=120), True),
            ("shiprocket_tracking_url", sa.String(length=500), True),
        ]:
            if name not in oc:
                op.add_column("orders", sa.Column(name, ctype, nullable=nullable))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("orders"):
        oc = _cols(inspector, "orders")
        for name in (
            "shiprocket_tracking_url",
            "shiprocket_tracking_status",
            "shiprocket_courier_name",
            "shiprocket_awb_code",
            "shiprocket_shipment_id",
            "shiprocket_order_id",
            "razorpay_refund_id",
            "razorpay_signature",
            "razorpay_payment_id",
            "razorpay_order_id",
        ):
            if name in oc:
                op.drop_column("orders", name)
    if inspector.has_table("store_settings"):
        sc = _cols(inspector, "store_settings")
        for name in ("our_story_vision", "our_story_mission", "our_story_body", "our_story_heading"):
            if name in sc:
                op.drop_column("store_settings", name)
    if inspector.has_table("customer_profiles"):
        cc = _cols(inspector, "customer_profiles")
        if "username_hash" in cc:
            op.drop_index("ix_customer_profiles_username_hash", table_name="customer_profiles")
            op.drop_column("customer_profiles", "username_hash")
        if "username" in cc:
            op.drop_column("customer_profiles", "username")
