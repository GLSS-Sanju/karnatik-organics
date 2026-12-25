"""Pytest fixtures for isolated backend API, security, and end-to-end journey tests."""

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.cache import public_cache  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, get_engine, get_session_factory, reset_engine  # noqa: E402
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.user import AdminUser, Role, User  # noqa: E402
from app.seed import seed_database  # noqa: E402
from sqlalchemy import select  # noqa: E402


@pytest.fixture()
def test_env(tmp_path):
    """Configure isolated database and temporary upload directory per test."""
    db_url = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test_karnatik.db'}"
    upload_dir = tmp_path / "uploads"
    home_upload_dir = tmp_path / "home"
    upload_dir.mkdir(parents=True, exist_ok=True)
    home_upload_dir.mkdir(parents=True, exist_ok=True)

    os.environ["APP_ENV"] = "testing"
    os.environ["DATABASE_URL"] = db_url
    os.environ["UPLOAD_DIR"] = str(upload_dir)
    os.environ["HOME_UPLOAD_DIR"] = str(home_upload_dir)
    os.environ["COOKIE_SECURE"] = "false"
    os.environ["SECRET_KEY"] = "testing-secret-key-at-least-32-bytes-long-123456"
    os.environ["BOOTSTRAP_ADMIN_EMAIL"] = "owner@karnatik.test"
    os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = "KarnatikBoss!2026"

    get_settings.cache_clear()
    reset_engine()
    rate_limiter.reset()
    public_cache.clear()

    engine = get_engine()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = get_session_factory()()
    try:
        seed_database(db, create_bootstrap_admin=True)
        # Also create an order_staff user for RBAC permission tests
        staff_role = db.execute(select(Role).where(Role.name == "order_staff")).scalar_one()
        staff_user = User(
            email="staff@karnatik.test",
            password_hash=hash_password("KarnatikDesk!2026"),
            user_type="admin",
            is_active=True,
        )
        db.add(staff_user)
        db.flush()
        db.add(
            AdminUser(
                user_id=staff_user.id,
                role_id=staff_role.id,
                display_name="Order Staff",
            )
        )
        db.commit()
    finally:
        db.close()

    yield {"db_url": db_url, "upload_dir": upload_dir, "home_upload_dir": home_upload_dir}

    reset_engine()
    get_settings.cache_clear()


@pytest.fixture()
def client(test_env):
    """Return a TestClient wired with CSRF helper headers."""
    app = create_app()
    with TestClient(app) as tc:
        csrf_res = tc.get("/api/v1/auth/csrf")
        assert csrf_res.status_code == 200
        tc.headers.update({"X-CSRF-Token": csrf_res.json()["csrf_token"]})
        yield tc


def get_new_client(app) -> TestClient:
    """Create a fresh isolated TestClient sharing the active test DB."""
    tc = TestClient(app)
    csrf_res = tc.get("/api/v1/auth/csrf")
    tc.headers.update({"X-CSRF-Token": csrf_res.json()["csrf_token"]})
    return tc
