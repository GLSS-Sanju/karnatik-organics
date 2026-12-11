"""Create missing tables/migrations and run database seed using existing backend/.env DATABASE_URL.

Usage (from backend\\):
    .\\.venv\\Scripts\\python.exe scripts\\sync_schema_and_seed.py
"""

from __future__ import annotations

import sys

from _db_init_common import BACKEND_DIR, ensure_schema_and_seed


def main() -> int:
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    from app.core.config import get_settings

    get_settings.cache_clear()
    settings = get_settings()
    rc = ensure_schema_and_seed(settings.database_url)
    if rc == 0:
        print("\nSchema sync and seeding complete!")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
