"""Add HMAC-SHA256 credential/lookup hashes and widen PII columns for Fernet encryption at rest.

Revision ID: 0002_crypto_credentials_pii
Revises: 0001_initial_schema
Create Date: 2026-12-12
"""

import json
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from app.core.security import decrypt_pii, encrypt_pii, hash_lookup_key

revision: str = "0002_crypto_credentials_pii"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _drop_email_uniqueness(table_name: str) -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    dropped = set()
    for uc in inspector.get_unique_constraints(table_name):
        name = uc.get("name")
        if uc.get("column_names") == ["email"] and name and name not in dropped:
            op.drop_constraint(name, table_name, type_="unique")
            dropped.add(name)
    for idx in inspector.get_indexes(table_name):
        name = idx.get("name")
        if not name or name in dropped:
            continue
        if name == "ix_users_email_lower" or (idx.get("unique") and idx.get("column_names") == ["email"]):
            op.drop_index(name, table_name=table_name)
            dropped.add(name)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    # 1. Users: add email_hash and replace unique email with encrypted Text
    user_cols = {c["name"] for c in inspector.get_columns("users")}
    if "email_hash" not in user_cols:
        op.add_column("users", sa.Column("email_hash", sa.String(length=64), nullable=True))
    _drop_email_uniqueness("users")
    op.alter_column(
        "users",
        "email",
        existing_type=sa.String(length=255),
        type_=sa.Text(),
        existing_nullable=False,
    )

    # 2. Customer Profiles: add mobile_hash and widen full_name / mobile_number
    cp_cols = {c["name"] for c in inspector.get_columns("customer_profiles")}
    if "mobile_hash" not in cp_cols:
        op.add_column("customer_profiles", sa.Column("mobile_hash", sa.String(length=64), nullable=True))
    op.alter_column(
        "customer_profiles",
        "full_name",
        existing_type=sa.String(length=120),
        type_=sa.Text(),
        existing_nullable=False,
    )
    op.alter_column(
        "customer_profiles",
        "mobile_number",
        existing_type=sa.String(length=20),
        type_=sa.Text(),
        existing_nullable=False,
    )

    # 3. Addresses: widen personal name, mobile, and street columns
    op.alter_column("addresses", "recipient_name", existing_type=sa.String(length=120), type_=sa.Text(), existing_nullable=False)
    op.alter_column("addresses", "mobile_number", existing_type=sa.String(length=20), type_=sa.Text(), existing_nullable=False)
    op.alter_column("addresses", "address_line1", existing_type=sa.String(length=255), type_=sa.Text(), existing_nullable=False)
    op.alter_column("addresses", "address_line2", existing_type=sa.String(length=255), type_=sa.Text(), existing_nullable=True)
    op.alter_column("addresses", "landmark", existing_type=sa.String(length=150), type_=sa.Text(), existing_nullable=True)

    # 4. Orders: widen snapshot contact columns
    op.alter_column("orders", "customer_name_snapshot", existing_type=sa.String(length=120), type_=sa.Text(), existing_nullable=False)
    op.alter_column("orders", "customer_email_snapshot", existing_type=sa.String(length=255), type_=sa.Text(), existing_nullable=False)
    op.alter_column("orders", "customer_mobile_snapshot", existing_type=sa.String(length=20), type_=sa.Text(), existing_nullable=False)

    # 5. Contact Messages & Newsletter Subscribers
    op.alter_column("contact_messages", "name", existing_type=sa.String(length=120), type_=sa.Text(), existing_nullable=False)
    op.alter_column("contact_messages", "email", existing_type=sa.String(length=255), type_=sa.Text(), existing_nullable=False)
    op.alter_column("contact_messages", "phone", existing_type=sa.String(length=20), type_=sa.Text(), existing_nullable=True)

    ns_cols = {c["name"] for c in inspector.get_columns("newsletter_subscribers")}
    if "email_hash" not in ns_cols:
        op.add_column("newsletter_subscribers", sa.Column("email_hash", sa.String(length=64), nullable=True))
    _drop_email_uniqueness("newsletter_subscribers")
    op.alter_column(
        "newsletter_subscribers",
        "email",
        existing_type=sa.String(length=255),
        type_=sa.Text(),
        existing_nullable=False,
    )

    # 6. Backfill existing plaintext rows to cryptographic hashes + Fernet ciphertexts
    for uid, raw_email in bind.execute(sa.text("SELECT id, email FROM users")).all():
        plain = decrypt_pii(raw_email) or ""
        bind.execute(
            sa.text("UPDATE users SET email = :enc, email_hash = :eh WHERE id = :id"),
            {"enc": encrypt_pii(plain), "eh": hash_lookup_key(plain, purpose="email"), "id": uid},
        )

    for cpid, full_name, mobile in bind.execute(
        sa.text("SELECT id, full_name, mobile_number FROM customer_profiles")
    ).all():
        plain_name = decrypt_pii(full_name) or ""
        plain_mob = decrypt_pii(mobile) or ""
        bind.execute(
            sa.text(
                "UPDATE customer_profiles SET full_name = :fn, mobile_number = :mob, mobile_hash = :mh WHERE id = :id"
            ),
            {
                "fn": encrypt_pii(plain_name),
                "mob": encrypt_pii(plain_mob),
                "mh": hash_lookup_key(plain_mob, purpose="mobile"),
                "id": cpid,
            },
        )

    for aid, rname, mob, l1, l2, lm in bind.execute(
        sa.text(
            "SELECT id, recipient_name, mobile_number, address_line1, address_line2, landmark FROM addresses"
        )
    ).all():
        bind.execute(
            sa.text(
                "UPDATE addresses SET recipient_name=:rn, mobile_number=:m, address_line1=:a1, address_line2=:a2, landmark=:lm WHERE id=:id"
            ),
            {
                "rn": encrypt_pii(decrypt_pii(rname)),
                "m": encrypt_pii(decrypt_pii(mob)),
                "a1": encrypt_pii(decrypt_pii(l1)),
                "a2": encrypt_pii(decrypt_pii(l2)) if l2 else l2,
                "lm": encrypt_pii(decrypt_pii(lm)) if lm else lm,
                "id": aid,
            },
        )

    for oid, cname, cemail, cmob, snap in bind.execute(
        sa.text(
            "SELECT id, customer_name_snapshot, customer_email_snapshot, customer_mobile_snapshot, shipping_address_snapshot FROM orders"
        )
    ).all():
        parsed_snap = json.loads(snap) if isinstance(snap, str) else snap
        if isinstance(parsed_snap, dict) and "_enc" not in parsed_snap:
            snap_payload = json.dumps({"_enc": encrypt_pii(json.dumps(parsed_snap, ensure_ascii=False))})
        else:
            snap_payload = snap if isinstance(snap, str) else json.dumps(parsed_snap)
        bind.execute(
            sa.text(
                "UPDATE orders SET customer_name_snapshot=:cn, customer_email_snapshot=:ce, customer_mobile_snapshot=:cm, shipping_address_snapshot=:sa WHERE id=:id"
            ),
            {
                "cn": encrypt_pii(decrypt_pii(cname)),
                "ce": encrypt_pii(decrypt_pii(cemail)),
                "cm": encrypt_pii(decrypt_pii(cmob)),
                "sa": snap_payload,
                "id": oid,
            },
        )

    for cmid, cname, cemail, cphone in bind.execute(
        sa.text("SELECT id, name, email, phone FROM contact_messages")
    ).all():
        bind.execute(
            sa.text("UPDATE contact_messages SET name=:n, email=:e, phone=:p WHERE id=:id"),
            {
                "n": encrypt_pii(decrypt_pii(cname)),
                "e": encrypt_pii(decrypt_pii(cemail)),
                "p": encrypt_pii(decrypt_pii(cphone)) if cphone else cphone,
                "id": cmid,
            },
        )

    for nsid, raw_email in bind.execute(sa.text("SELECT id, email FROM newsletter_subscribers")).all():
        plain = decrypt_pii(raw_email) or ""
        bind.execute(
            sa.text("UPDATE newsletter_subscribers SET email=:enc, email_hash=:eh WHERE id=:id"),
            {"enc": encrypt_pii(plain), "eh": hash_lookup_key(plain, purpose="newsletter"), "id": nsid},
        )

    # 7. Enforce NOT NULL and create unique hash indexes
    op.alter_column("users", "email_hash", existing_type=sa.String(length=64), nullable=False)
    op.create_index("ix_users_email_hash", "users", ["email_hash"], unique=True)
    op.create_index("ix_customer_profiles_mobile_hash", "customer_profiles", ["mobile_hash"])
    op.alter_column("newsletter_subscribers", "email_hash", existing_type=sa.String(length=64), nullable=False)
    op.create_index(
        "ix_newsletter_subscribers_email_hash", "newsletter_subscribers", ["email_hash"], unique=True
    )


def downgrade() -> None:
    op.drop_index("ix_newsletter_subscribers_email_hash", table_name="newsletter_subscribers")
    op.drop_index("ix_customer_profiles_mobile_hash", table_name="customer_profiles")
    op.drop_index("ix_users_email_hash", table_name="users")
    op.drop_column("newsletter_subscribers", "email_hash")
    op.drop_column("customer_profiles", "mobile_hash")
    op.drop_column("users", "email_hash")
