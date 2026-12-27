"""Add GST configuration, product HSN/GST rate, and immutable order invoice tax snapshots.

Revision ID: 0012_gst_billing
Revises: 0011_branding_theme
Create Date: 2026-12-26
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0012_gst_billing"
down_revision: Union[str, None] = "0011_branding_theme"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _cols(inspector, table: str) -> set[str]:
    return {c["name"] for c in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if inspector.has_table("store_settings"):
        sc = _cols(inspector, "store_settings")
        for name, ctype, nullable, default in [
            ("gst_enabled", sa.Boolean(), False, sa.false()),
            ("gstin", sa.String(length=20), False, ""),
            ("business_state", sa.String(length=100), False, "Karnataka"),
            ("default_gst_percent", sa.Numeric(5, 2), False, "18.00"),
            ("gst_price_mode", sa.String(length=16), False, "inclusive"),
            ("invoice_prefix", sa.String(length=16), False, "KO-INV"),
        ]:
            if name not in sc:
                op.add_column("store_settings", sa.Column(name, ctype, nullable=nullable, server_default=default))

    if inspector.has_table("products"):
        pc = _cols(inspector, "products")
        if "gst_percent" not in pc:
            op.add_column("products", sa.Column("gst_percent", sa.Numeric(5, 2), nullable=True))
        if "hsn_code" not in pc:
            op.add_column("products", sa.Column("hsn_code", sa.String(length=20), nullable=True))

    if inspector.has_table("orders"):
        oc = _cols(inspector, "orders")
        for name, ctype, nullable, default in [
            ("invoice_number", sa.String(length=40), True, None),
            ("gst_enabled_snapshot", sa.Boolean(), False, sa.false()),
            ("gstin_snapshot", sa.String(length=20), False, ""),
            ("gst_price_mode_snapshot", sa.String(length=16), False, "inclusive"),
            ("gst_place_of_supply", sa.String(length=100), False, ""),
            ("taxable_value_inr", sa.Numeric(10, 2), False, "0.00"),
            ("cgst_inr", sa.Numeric(10, 2), False, "0.00"),
            ("sgst_inr", sa.Numeric(10, 2), False, "0.00"),
            ("igst_inr", sa.Numeric(10, 2), False, "0.00"),
            ("total_gst_inr", sa.Numeric(10, 2), False, "0.00"),
        ]:
            if name not in oc:
                op.add_column("orders", sa.Column(name, ctype, nullable=nullable, server_default=default))

    if inspector.has_table("order_items"):
        ic = _cols(inspector, "order_items")
        for name, ctype, nullable, default in [
            ("hsn_code_snapshot", sa.String(length=20), True, None),
            ("gst_percent_snapshot", sa.Numeric(5, 2), False, "0.00"),
            ("taxable_value_inr", sa.Numeric(10, 2), False, "0.00"),
            ("gst_amount_inr", sa.Numeric(10, 2), False, "0.00"),
            ("cgst_inr", sa.Numeric(10, 2), False, "0.00"),
            ("sgst_inr", sa.Numeric(10, 2), False, "0.00"),
            ("igst_inr", sa.Numeric(10, 2), False, "0.00"),
        ]:
            if name not in ic:
                op.add_column("order_items", sa.Column(name, ctype, nullable=nullable, server_default=default))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table, names in [
        (
            "order_items",
            ["igst_inr", "sgst_inr", "cgst_inr", "gst_amount_inr", "taxable_value_inr", "gst_percent_snapshot", "hsn_code_snapshot"],
        ),
        (
            "orders",
            ["total_gst_inr", "igst_inr", "sgst_inr", "cgst_inr", "taxable_value_inr", "gst_place_of_supply", "gst_price_mode_snapshot", "gstin_snapshot", "gst_enabled_snapshot", "invoice_number"],
        ),
        ("products", ["hsn_code", "gst_percent"]),
        ("store_settings", ["invoice_prefix", "gst_price_mode", "default_gst_percent", "business_state", "gstin", "gst_enabled"]),
    ]:
        if inspector.has_table(table):
            existing = _cols(inspector, table)
            for name in names:
                if name in existing:
                    op.drop_column(table, name)
