"""CLI entrypoint for monthly automated database backup (invoked by cron / systemd timer)."""

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import session_scope  # noqa: E402
from app.services.backup_service import run_scheduled_backup_if_due  # noqa: E402


def main() -> int:
    with session_scope() as db:
        run = run_scheduled_backup_if_due(db)
        if run is None:
            print("No monthly backup due.")
            return 0
        print(
            f"Backup {run.status}: {run.filename} ({run.file_size_bytes} bytes, email_sent={run.email_sent})"
        )
        return 0 if run.status == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
