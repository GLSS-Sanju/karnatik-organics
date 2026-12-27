"""Add website branding, logo, favicon, OG image, and theme colour columns to store_settings.

Revision ID: 0011_branding_theme
Revises: 0010_spin_wheel
Create Date: 2026-12-26
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011_branding_theme"
down_revision: Union[str, None] = "0010_spin_wheel"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _existing_cols(inspector, table: str) -> set[str]:
    return {col["name"] for col in inspector.get_columns(table)}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("store_settings"):
        return
    cols = _existing_cols(inspector, "store_settings")

    additions = [
        ("tagline", sa.String(length=160), False, "Feel the real. Be the real."),
        ("logo_url", sa.String(length=300), True, None),
        ("previous_logo_url", sa.String(length=300), True, None),
        ("favicon_url", sa.String(length=300), True, None),
        ("og_image_url", sa.String(length=300), True, None),
        ("brand_primary_hex", sa.String(length=7), False, "#183D27"),
        ("brand_hover_hex", sa.String(length=7), False, "#214B32"),
        ("branding_version", sa.Integer(), False, "1"),
    ]
    for name, col_type, nullable, default in additions:
        if name not in cols:
            op.add_column(
                "store_settings",
                sa.Column(
                    name,
                    col_type,
                    nullable=nullable,
                    server_default=default if default is not None else None,
                ),
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("store_settings"):
        return
    cols = _existing_cols(inspector, "store_settings")
    for name in (
        "branding_version",
        "brand_hover_hex",
        "brand_primary_hex",
        "og_image_url",
        "favicon_url",
        "previous_logo_url",
        "logo_url",
        "tagline",
    ):
        if name in cols:
            op.drop_column("store_settings", name)
