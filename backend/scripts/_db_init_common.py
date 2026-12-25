"""Shared environment-update, migration, and seeding helpers for local DB setup scripts."""

from __future__ import annotations

import re
import secrets
import string
import subprocess
import sys
from pathlib import Path
from typing import Optional

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
ENV_FILE = BACKEND_DIR / ".env"
ENV_EXAMPLE = PROJECT_ROOT / ".env.example"

APP_DB_USER = "karnatik_user"
APP_DB_NAME = "karnatik_organics"


def generate_url_safe_password(length: int = 24) -> str:
    """Generate a strong alphanumeric password that never requires URL percent-encoding."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def parse_port(raw: str, default: int) -> Optional[int]:
    """Parse TCP port in range 1..65535; return None if invalid."""
    text = raw.strip() or str(default)
    try:
        port = int(text)
    except ValueError:
        return None
    return port if 1 <= port <= 65535 else None


def update_env_database_url(env_path: Path, database_url: str) -> None:
    """Replace or insert DATABASE_URL in backend/.env while preserving all other settings."""
    if env_path.exists():
        lines = env_path.read_text(encoding="utf-8").splitlines()
    elif ENV_EXAMPLE.exists():
        lines = ENV_EXAMPLE.read_text(encoding="utf-8").splitlines()
    else:
        lines = []

    updated = False
    new_lines = []
    for line in lines:
        if re.match(r"^\s*DATABASE_URL\s*=", line):
            new_lines.append(f"DATABASE_URL={database_url}")
            updated = True
        else:
            new_lines.append(line)

    if not updated:
        new_lines.append(f"DATABASE_URL={database_url}")

    env_path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def ensure_schema_and_seed(database_url: str) -> int:
    """Apply Alembic migrations (recovering partial initial schemas safely) and seed data."""
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from sqlalchemy import inspect, text

    import app.models  # noqa: F401
    from app.core.database import Base, create_db_engine

    engine = create_db_engine(database_url)
    try:
        tables = set(inspect(engine).get_table_names())
        revision_count = 0
        if "alembic_version" in tables:
            with engine.connect() as conn:
                revision_count = conn.execute(
                    text("SELECT COUNT(*) FROM alembic_version")
                ).scalar_one()
    finally:
        engine.dispose()

    non_alembic_tables = tables - {"alembic_version"}
    if database_url.startswith("sqlite") and (not non_alembic_tables or revision_count == 0):
        print("Initializing SQLite schema cleanly via SQLAlchemy metadata and stamping Alembic head...")
        sqlite_engine = create_db_engine(database_url)
        try:
            Base.metadata.create_all(bind=sqlite_engine, checkfirst=True)
        finally:
            sqlite_engine.dispose()
        mig = subprocess.run([sys.executable, "-m", "alembic", "stamp", "head"], cwd=BACKEND_DIR)
    elif non_alembic_tables and revision_count == 0:
        print("Detected partial schema with no recorded Alembic revision; creating missing tables...")
        repair_engine = create_db_engine(database_url)
        try:
            Base.metadata.create_all(bind=repair_engine, checkfirst=True)
        finally:
            repair_engine.dispose()
        mig = subprocess.run([sys.executable, "-m", "alembic", "stamp", "head"], cwd=BACKEND_DIR)
    else:
        print("Running Alembic migrations...")
        mig = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=BACKEND_DIR)

    if mig.returncode != 0:
        print("Alembic migration failed.", file=sys.stderr)
        return mig.returncode

    print("Seeding initial store settings, products, and bootstrap admin...")
    seed = subprocess.run([sys.executable, "-m", "app.seed"], cwd=BACKEND_DIR)
    if seed.returncode != 0:
        print("Database seeding failed.", file=sys.stderr)
        return seed.returncode

    return 0


def run_migrations_and_seed() -> int:
    """Execute Alembic migrations and database seed using active backend/.env settings."""
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))
    from app.core.config import get_settings

    get_settings.cache_clear()
    return ensure_schema_and_seed(get_settings().database_url)
