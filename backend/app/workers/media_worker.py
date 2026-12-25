"""Standalone single-instance background media conversion worker for Karnatik Organics.

Run separately from Gunicorn API workers so FFmpeg conversions are strictly limited
to one job at a time across the entire server, capped with systemd CPU/memory quotas,
and survive API restarts.

Usage (from backend/):
    .\\.venv\\Scripts\\python.exe -m app.workers.media_worker
"""

from __future__ import annotations

import logging
import signal
import time
from datetime import timedelta
from typing import Optional
import uuid

from sqlalchemy import select

from app.core.database import get_session_factory, utcnow
from app.models.homepage import HomeVideo
from app.models.product import ProductVideo
from app.services.media_service import process_product_video_item, process_video_item

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

POLL_INTERVAL_SECONDS = 3.0
STALE_CONVERTING_MINUTES = 15

_shutdown = False


def _handle_signal(_signum, _frame) -> None:
    global _shutdown
    logger.info("Shutdown signal received; finishing current job if any.")
    _shutdown = True


def claim_next_pending_job() -> Optional[tuple[str, uuid.UUID]]:
    """Claim the oldest pending home or product video job, reclaiming stale 'converting' jobs."""
    stale_cutoff = utcnow() - timedelta(minutes=STALE_CONVERTING_MINUTES)
    db = get_session_factory()()
    try:
        for kind, model in (("home", HomeVideo), ("product", ProductVideo)):
            pending = db.execute(
                select(model)
                .where(
                    model.source_path.is_not(None),
                    (model.processing_status == "uploading")
                    | (
                        (model.processing_status == "converting")
                        & (model.updated_at <= stale_cutoff)
                    ),
                )
                .order_by(model.created_at.asc())
                .limit(1)
            ).scalar_one_or_none()
            if pending:
                pending.processing_status = "converting"
                pending.updated_at = utcnow()
                db.commit()
                return (kind, pending.id)
        return None
    finally:
        db.close()


def claim_next_pending_video_id() -> Optional[uuid.UUID]:
    """Backwards-compatible helper returning the next pending HomeVideo ID if any."""
    job = claim_next_pending_job()
    if job and job[0] == "home":
        return job[1]
    return None


def run_worker_forever(poll_seconds: float = POLL_INTERVAL_SECONDS) -> None:
    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)
    logger.info("Karnatik Organics standalone media worker started.")
    while not _shutdown:
        try:
            job = claim_next_pending_job()
            if job is not None:
                kind, vid_id = job
                logger.info("Processing %s video %s", kind, vid_id)
                if kind == "product":
                    process_product_video_item(vid_id)
                else:
                    process_video_item(vid_id)
                continue
        except Exception as exc:
            logger.warning("Media worker poll error (%s)", type(exc).__name__)
        time.sleep(poll_seconds)
    logger.info("Media worker stopped cleanly.")


if __name__ == "__main__":
    run_worker_forever()
