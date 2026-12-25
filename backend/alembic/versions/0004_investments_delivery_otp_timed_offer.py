"""Add investment_records, delivery OTP/assignment on orders, and timed top offer fields on store_settings.

Revision ID: 0004_invest_otp_offer
Revises: 0003_sha512_crm_coupons
Create Date: 2026-12-21
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004_invest_otp_offer"
down_revision: Union[str, None] = "0003_sha512_crm_coupons"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _add_column_if_missing(inspector: sa.Inspector, table: str, column: sa.Column) -> None:
    cols = {c["name"] for c in inspector.get_columns(table)}
    if column.name not in cols:
        op.add_column(table, column)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # 1. Orders: delivery assignment, customer Delivery OTP & emergency Super-Admin override
    _add_column_if_missing(
        inspector,
        "orders",
        sa.Column("assigned_delivery_user_id", sa.Uuid(as_uuid=True), nullable=True),
    )
    _add_column_if_missing(
        inspector, "orders", sa.Column("delivery_otp_encrypted", sa.Text(), nullable=True)
    )
    _add_column_if_missing(
        inspector, "orders", sa.Column("delivery_otp_hash", sa.String(length=128), nullable=True)
    )
    _add_column_if_missing(
        inspector,
        "orders",
        sa.Column("delivery_otp_generated_at", sa.DateTime(timezone=True), nullable=True),
    )
    _add_column_if_missing(
        inspector,
        "orders",
        sa.Column("delivery_otp_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    _add_column_if_missing(
        inspector,
        "orders",
        sa.Column("delivery_otp_attempts", sa.Integer(), nullable=False, server_default="0"),
    )
    _add_column_if_missing(
        inspector,
        "orders",
        sa.Column("delivery_override_reason", sa.String(length=255), nullable=True),
    )

    # 2. Store Settings: top offer percentage, promo code & active time window
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("promo_offer_percent", sa.Numeric(5, 2), nullable=False, server_default="0.00"),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("promo_offer_code", sa.String(length=40), nullable=False, server_default=""),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("promo_starts_at", sa.DateTime(timezone=True), nullable=True),
    )
    _add_column_if_missing(
        inspector,
        "store_settings",
        sa.Column("promo_ends_at", sa.DateTime(timezone=True), nullable=True),
    )

    # 3. Super-Admin soap capital & operations investment ledger
    if not inspector.has_table("investment_records"):
        op.create_table(
            "investment_records",
            sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("category", sa.String(length=60), nullable=False, server_default="raw_materials"),
            sa.Column("amount_inr", sa.Numeric(12, 2), nullable=False),
            sa.Column("notes", sa.String(length=500), nullable=True),
            sa.Column("invested_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column(
                "recorded_by_user_id",
                sa.Uuid(as_uuid=True),
                sa.ForeignKey("users.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.CheckConstraint("amount_inr > 0", name="ck_investments_amount_pos"),
        )
        op.create_index("ix_investment_records_invested_at", "investment_records", ["invested_at"])

    # 4. Enforce Super-Admin-only financial reporting by revoking reports.read from store_manager
    mgr_role = bind.execute(sa.text("SELECT id FROM roles WHERE name = 'store_manager'")).fetchone()
    rep_perm = bind.execute(sa.text("SELECT id FROM permissions WHERE code = 'reports.read'")).fetchone()
    if mgr_role and rep_perm:
        bind.execute(
            sa.text("DELETE FROM role_permissions WHERE role_id = :rid AND permission_id = :pid"),
            {"rid": mgr_role[0], "pid": rep_perm[0]},
        )


def downgrade() -> None:
    op.drop_table("investment_records")
    for col in (
        "promo_ends_at",
        "promo_starts_at",
        "promo_offer_code",
        "promo_offer_percent",
    ):
        op.drop_column("store_settings", col)
    for col in (
        "delivery_override_reason",
        "delivery_otp_attempts",
        "delivery_otp_verified_at",
        "delivery_otp_generated_at",
        "delivery_otp_hash",
        "delivery_otp_encrypted",
        "assigned_delivery_user_id",
    ):
        op.drop_column("orders", col)
