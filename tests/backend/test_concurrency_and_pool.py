"""Concurrency & SQLite pooling regression test (100 and 200 concurrent GET /api/v1/products)."""

from concurrent.futures import ThreadPoolExecutor

from sqlalchemy.pool import NullPool

from app.core.cache import public_cache
from app.core.database import get_engine
from app.main import create_app
from tests.backend.conftest import get_new_client


def test_sqlite_uses_nullpool_and_handles_100_and_200_concurrent_requests(test_env):
    app = create_app()
    eng = get_engine()
    assert isinstance(eng.pool, NullPool)

    def fetch_once(_idx: int) -> int:
        tc = get_new_client(app)
        return tc.get("/api/v1/products").status_code

    # 100 concurrent uncached / cold requests
    public_cache.clear()
    with ThreadPoolExecutor(max_workers=25) as ex:
        statuses_100 = list(ex.map(fetch_once, range(100)))
    assert len(statuses_100) == 100
    assert all(s == 200 for s in statuses_100), set(statuses_100)

    # 200 concurrent requests (cached hot path + zero pool exhaustion)
    with ThreadPoolExecutor(max_workers=40) as ex:
        statuses_200 = list(ex.map(fetch_once, range(200)))
    assert len(statuses_200) == 200
    assert all(s == 200 for s in statuses_200), set(statuses_200)
