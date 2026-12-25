"""Initialize a lightweight single-file SQLite database ("LiteSQL") for Karnatik Organics.

Creates backend/data/karnatik_organics.db, sets DATABASE_URL in backend/.env,
applies all Alembic migrations (through 0004_invest_otp_offer), and seeds initial data.

Usage (from backend\\):
    .\\.venv\\Scripts\\python.exe scripts\\init_local_sqlite.py
"""

from __future__ import annotations

import sys

from _db_init_common import BACKEND_DIR, ENV_FILE, ensure_schema_and_seed, update_env_database_url


def main() -> int:
    data_dir = BACKEND_DIR / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    db_file = (data_dir / "karnatik_organics.db").resolve()
    database_url = f"sqlite:///{db_file.as_posix()}"

    update_env_database_url(ENV_FILE, database_url)
    print(f"Configured backend/.env DATABASE_URL -> {database_url}")

    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    rc = ensure_schema_and_seed(database_url)
    if rc == 0:
        print("\nSQLite database initialized cleanly!")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
