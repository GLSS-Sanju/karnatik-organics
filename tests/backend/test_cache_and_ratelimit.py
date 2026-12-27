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


def test_get_client_ip_vercel_trusted_and_non_vercel_spoof_blocked(monkeypatch):
    from starlette.requests import Request
    from app.core.rate_limit import get_client_ip

    def make_req(client_host: str, headers: dict[str, str]) -> Request:
        return Request(
            {
                "type": "http",
                "method": "GET",
                "path": "/api/v1/products",
                "client": (client_host, 12345),
                "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()],
            }
        )

    # Non-Vercel direct client cannot spoof X-Real-IP / X-Forwarded-For / X-Vercel-Forwarded-For
    monkeypatch.delenv("VERCEL", raising=False)
    spoofed = make_req(
        "203.0.113.10",
        {
            "x-real-ip": "1.1.1.1",
            "x-vercel-forwarded-for": "2.2.2.2",
            "x-forwarded-for": "3.3.3.3",
        },
    )
    assert get_client_ip(spoofed) == "203.0.113.10"

    # On Vercel, platform-provided headers resolve real client IP (not shared internal proxy IP)
    monkeypatch.setenv("VERCEL", "1")
    v_real = make_req("10.0.0.5", {"x-real-ip": "198.51.100.42"})
    assert get_client_ip(v_real) == "198.51.100.42"

    v_fwd = make_req("10.0.0.5", {"x-vercel-forwarded-for": "198.51.100.77"})
    assert get_client_ip(v_fwd) == "198.51.100.77"

    # Rightmost hop in X-Forwarded-For wins over spoofed left hop
    v_xff = make_req("10.0.0.5", {"x-forwarded-for": "8.8.8.8, 198.51.100.99"})
    assert get_client_ip(v_xff) == "198.51.100.99"
