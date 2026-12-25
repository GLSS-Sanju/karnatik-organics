"""Tests for cross-worker cache/rate-limiter interfaces, bounded eviction, and instant invalidation."""

from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.core.cache import SharedCache, public_cache
from app.core.rate_limit import RateLimiter
from tests.backend.test_homepage_features import _login_admin


def test_shared_cache_memory_ttl_and_bounded_eviction():
    cache = SharedCache(max_entries=3)
    cache.set_json("k1", {"v": 1}, ttl_seconds=60)
    cache.set_json("k2", {"v": 2}, ttl_seconds=60)
    cache.set_json("k3", {"v": 3}, ttl_seconds=60)
    assert cache.get_json("k1") == {"v": 1}

    # Adding 4th entry evicts least recently used (k2)
    cache.set_json("k4", {"v": 4}, ttl_seconds=60)
    assert cache.get_json("k2") is None
    assert cache.get_json("k1") == {"v": 1}
    assert cache.get_json("k4") == {"v": 4}

    cache.delete("k1")
    assert cache.get_json("k1") is None


def test_public_cache_invalidates_immediately_on_admin_settings_update(client):
    _login_admin(client, "owner@karnatik.test", "KarnatikBoss!2026")

    # Warm public store-info cache
    r1 = client.get("/api/v1/public/store-info")
    assert r1.status_code == 200
    assert public_cache.get_json("public:store_info") is not None

    # Admin updates store name -> cache must invalidate immediately
    upd = client.patch("/api/v1/admin/settings", json={"business_name": "Karnatik Fresh Name"})
    assert upd.status_code == 200
    assert public_cache.get_json("public:store_info") is None

    r2 = client.get("/api/v1/public/store-info")
    assert r2.status_code == 200
    assert r2.json()["business_name"] == "Karnatik Fresh Name"


def test_rate_limiter_redis_pipeline_enforcement_and_memory_cap():
    rl = RateLimiter(max_buckets=5)
    for i in range(10):
        rl.check("b", f"ip-{i}", max_requests=2, window_seconds=60)
    assert len(rl._events) <= 6

    # Mock Redis sliding-window pipeline returning count >= limit -> HTTP 429
    mock_pipe = MagicMock()
    mock_pipe.execute.return_value = [0, 3, True, True]
    mock_redis = MagicMock()
    mock_redis.pipeline.return_value = mock_pipe
    rl._get_redis = lambda: mock_redis  # type: ignore[method-assign]

    with pytest.raises(HTTPException) as exc:
        rl.check("login", "1.2.3.4", max_requests=3, window_seconds=60)
    assert exc.value.status_code == 429
    mock_redis.zrem.assert_called_once()
