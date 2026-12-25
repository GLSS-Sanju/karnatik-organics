"""Tests for health probes, standalone media worker claiming, and expired session cleanup."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.core.database import get_session_factory
from app.models.homepage import HomeVideo
from app.models.user import PasswordResetToken, User, UserSession
from app.workers.media_worker import claim_next_pending_video_id
from scripts.cleanup_expired_sessions import cleanup_expired_records


def test_health_live_and_ready_endpoints(client):
    live = client.get("/api/v1/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "ok"

    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["status"] == "ready"
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["storage"] == "ok"
    assert body["checks"]["disk"] == "ok"


def test_media_worker_claims_pending_and_reclaims_stale_jobs(test_env):
    db = get_session_factory()()
    try:
        stale_ts = datetime.now(timezone.utc) - timedelta(minutes=30)
        v_stale = HomeVideo(
            title="Stale Converting",
            source_path="/tmp/stale.mp4",
            processing_status="converting",
            updated_at=stale_ts,
        )
        v_fresh = HomeVideo(
            title="Fresh Uploading",
            source_path="/tmp/fresh.mp4",
            processing_status="uploading",
        )
        db.add_all([v_stale, v_fresh])
        db.commit()
        ids = {v_stale.id, v_fresh.id}
    finally:
        db.close()

    claimed1 = claim_next_pending_video_id()
    claimed2 = claim_next_pending_video_id()
    claimed3 = claim_next_pending_video_id()
    assert {claimed1, claimed2} == ids
    assert claimed3 is None


def test_cleanup_expired_sessions_and_reset_tokens(test_env):
    db = get_session_factory()()
    try:
        user = db.execute(select(User)).scalars().first()
        assert user is not None
        now = datetime.now(timezone.utc)
        db.add(
            UserSession(
                user_id=user.id,
                token_hash="a" * 128,
                session_scope="customer",
                expires_at=now - timedelta(hours=1),
            )
        )
        db.add(
            UserSession(
                user_id=user.id,
                token_hash="b" * 128,
                session_scope="customer",
                expires_at=now + timedelta(hours=5),
            )
        )
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash="c" * 128,
                expires_at=now - timedelta(minutes=5),
            )
        )
        db.commit()
    finally:
        db.close()

    summary = cleanup_expired_records(batch_size=10)
    assert summary["deleted_sessions"] == 1
    assert summary["deleted_password_resets"] == 1

    db = get_session_factory()()
    try:
        remaining = db.execute(select(UserSession)).scalars().all()
        assert len(remaining) == 1
        assert remaining[0].token_hash == "b" * 128
    finally:
        db.close()
