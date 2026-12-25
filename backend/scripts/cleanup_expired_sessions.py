"""Prune expired/revoked sessions and used/expired password reset tokens in bounded batches.

Intended to run daily via cron or systemd timer so `user_sessions` and `password_reset_tokens`
stay compact at 100,000+ registered users.

Usage (from backend/):
    .\\.venv\\Scripts\\python.exe scripts\\cleanup_expired_sessions.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import delete, or_, select

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import session_scope, utcnow  # noqa: E402
from app.models.user import PasswordResetToken, UserSession  # noqa: E402

BATCH_SIZE = 1000


def cleanup_expired_records(*, batch_size: int = BATCH_SIZE) -> dict:
    now = utcnow()
    deleted_sessions = 0
    deleted_resets = 0

    with session_scope() as db:
        while True:
            ids = (
                db.execute(
                    select(UserSession.id)
                    .where(
                        or_(
                            UserSession.expires_at < now,
                            UserSession.revoked_at.is_not(None),
                        )
                    )
                    .limit(batch_size)
                )
                .scalars()
                .all()
            )
            if not ids:
                break
            res = db.execute(delete(UserSession).where(UserSession.id.in_(ids)))
            deleted_sessions += int(res.rowcount or len(ids))
            db.flush()

        while True:
            ids = (
                db.execute(
                    select(PasswordResetToken.id)
                    .where(
                        or_(
                            PasswordResetToken.expires_at < now,
                            PasswordResetToken.used_at.is_not(None),
                        )
                    )
                    .limit(batch_size)
                )
                .scalars()
                .all()
            )
            if not ids:
                break
            res = db.execute(delete(PasswordResetToken).where(PasswordResetToken.id.in_(ids)))
            deleted_resets += int(res.rowcount or len(ids))
            db.flush()

    return {
        "deleted_sessions": deleted_sessions,
        "deleted_password_resets": deleted_resets,
    }


if __name__ == "__main__":
    summary = cleanup_expired_records()
    print(
        f"Cleanup complete: removed {summary['deleted_sessions']} sessions "
        f"and {summary['deleted_password_resets']} password reset tokens."
    )
