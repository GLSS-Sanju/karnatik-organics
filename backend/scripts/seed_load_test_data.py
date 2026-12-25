"""Synthetic load-test data generator (up to 100,000+ fake users & orders).

SAFETY GUARD: Refuses to run unless `--database-url` or `LOAD_TEST_DATABASE_URL` is explicitly
provided AND is distinct from the active `backend/.env` `DATABASE_URL` unless `--allow-same-url`
is supplied. Never run this script against production data.

Usage (from backend/):
    .\\.venv\\Scripts\\python.exe scripts\\seed_load_test_data.py ^
        --database-url sqlite:///./load_test_karnatik.db ^
        --users 100000 --orders 50000 --batch-size 2000
"""

from __future__ import annotations

import argparse
import os
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed synthetic users and orders into a test database.")
    parser.add_argument(
        "--database-url",
        default=os.environ.get("LOAD_TEST_DATABASE_URL", ""),
        help="Target disposable test database URL (required).",
    )
    parser.add_argument("--users", type=int, default=10000, help="Number of fake customers to create.")
    parser.add_argument("--orders", type=int, default=5000, help="Number of fake orders to create.")
    parser.add_argument("--batch-size", type=int, default=1000, help="Insert batch size.")
    parser.add_argument(
        "--allow-same-url",
        action="store_true",
        help="Override safety check if intentionally targeting a local test DB.",
    )
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    target_url = (args.database_url or "").strip()
    if not target_url:
        print(
            "ERROR: Pass --database-url or set LOAD_TEST_DATABASE_URL to a disposable test database.",
            file=sys.stderr,
        )
        return 2

    # Force settings to load against the target URL before importing app DB modules
    prev_env_url = os.environ.get("DATABASE_URL")
    if prev_env_url and prev_env_url.strip() == target_url and not args.allow_same_url:
        print("ERROR: Target URL matches DATABASE_URL; refusing to pollute active DB.", file=sys.stderr)
        return 2

    os.environ["DATABASE_URL"] = target_url
    from app.core.config import get_settings
    from app.core.database import Base, create_db_engine
    from app.core.security import encrypt_pii, hash_lookup_key, hash_password
    from app.models.order import Order, OrderItem
    from app.models.product import Product
    from app.models.user import CustomerProfile, User
    from app.seed import seed_database

    get_settings.cache_clear()
    engine = create_db_engine(target_url)
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    # Pre-compute ONE password hash so generating 100k fake users takes seconds, not hours
    shared_hash = hash_password("LoadTest!Synthetic2026")
    now = datetime.now(timezone.utc)
    run_tag = uuid.uuid4().hex[:6]

    db = SessionLocal()
    try:
        seed_database(db, create_bootstrap_admin=False)
        db.commit()
        products = db.execute(select(Product)).scalars().all()
        if not products:
            print("ERROR: No products found after seeding.", file=sys.stderr)
            return 1

        print(f"Seeding {args.users:,} synthetic customers into target DB (batch={args.batch_size})...")
        user_ids: List[uuid.UUID] = []
        created_users = 0
        while created_users < args.users:
            chunk = min(args.batch_size, args.users - created_users)
            user_rows = []
            prof_rows = []
            for idx in range(created_users, created_users + chunk):
                uid = uuid.uuid4()
                user_ids.append(uid)
                email = f"loaduser_{run_tag}_{idx}@example.invalid"
                mobile = f"9{idx:09d}"[-10:]
                created_at = now - timedelta(days=random.randint(0, 365))
                user_rows.append(
                    {
                        "id": uid,
                        "email": encrypt_pii(email),
                        "email_hash": hash_lookup_key(email, purpose="email"),
                        "password_hash": shared_hash,
                        "user_type": "customer",
                        "is_active": True,
                        "created_at": created_at,
                        "updated_at": created_at,
                    }
                )
                prof_rows.append(
                    {
                        "id": uuid.uuid4(),
                        "user_id": uid,
                        "full_name": encrypt_pii(f"Fake User {idx}"),
                        "mobile_number": encrypt_pii(mobile),
                        "mobile_hash": hash_lookup_key(mobile, purpose="mobile"),
                        "terms_accepted_at": created_at,
                        "created_at": created_at,
                        "updated_at": created_at,
                    }
                )
            db.bulk_insert_mappings(User, user_rows)
            db.bulk_insert_mappings(CustomerProfile, prof_rows)
            db.commit()
            created_users += chunk
            if created_users % (args.batch_size * 5) == 0 or created_users == args.users:
                print(f"  Users: {created_users:,}/{args.users:,}")

        if args.orders > 0 and user_ids:
            statuses = [
                "order_placed",
                "order_confirmed",
                "processing",
                "shipped",
                "delivered",
                "cancelled",
            ]
            print(f"Seeding {args.orders:,} synthetic orders...")
            created_orders = 0
            while created_orders < args.orders:
                chunk = min(args.batch_size, args.orders - created_orders)
                order_rows = []
                item_rows = []
                for idx in range(created_orders, created_orders + chunk):
                    oid = uuid.uuid4()
                    uid = random.choice(user_ids)
                    prod = random.choice(products)
                    qty = random.randint(1, 3)
                    unit_price = Decimal(prod.price_inr)
                    subtotal = (unit_price * qty).quantize(Decimal("0.01"))
                    shipping = Decimal("0.00") if subtotal >= Decimal("799.00") else Decimal("60.00")
                    total = subtotal + shipping
                    created_at = now - timedelta(days=random.randint(0, 180))
                    st = random.choice(statuses)
                    order_rows.append(
                        {
                            "id": oid,
                            "order_number": f"LT-{run_tag}-{idx:06d}",
                            "user_id": uid,
                            "customer_name_snapshot": encrypt_pii("Fake Buyer"),
                            "customer_email_snapshot": encrypt_pii(f"buyer_{idx}@example.invalid"),
                            "customer_mobile_snapshot": encrypt_pii("9000000000"),
                            "shipping_address_snapshot": {
                                "recipient_name": "Fake Buyer",
                                "city": "Shivamogga",
                                "state": "Karnataka",
                                "postal_code": "577204",
                            },
                            "subtotal_inr": subtotal,
                            "discount_inr": Decimal("0.00"),
                            "shipping_charge_inr": shipping,
                            "total_inr": total,
                            "status": st,
                            "tracking_stage": st,
                            "payment_method": "cod",
                            "payment_status": "paid" if st == "delivered" else "pending_collection",
                            "created_at": created_at,
                            "updated_at": created_at,
                        }
                    )
                    item_rows.append(
                        {
                            "id": uuid.uuid4(),
                            "order_id": oid,
                            "product_id": prod.id,
                            "product_name_snapshot": prod.name,
                            "weight_grams_snapshot": prod.weight_grams,
                            "unit_price_inr": unit_price,
                            "unit_cost_inr": Decimal("80.00"),
                            "quantity": qty,
                            "line_total_inr": subtotal,
                        }
                    )
                db.bulk_insert_mappings(Order, order_rows)
                db.bulk_insert_mappings(OrderItem, item_rows)
                db.commit()
                created_orders += chunk
                if created_orders % (args.batch_size * 5) == 0 or created_orders == args.orders:
                    print(f"  Orders: {created_orders:,}/{args.orders:,}")

        print("Synthetic load-test data seeding complete.")
        return 0
    finally:
        db.close()
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
