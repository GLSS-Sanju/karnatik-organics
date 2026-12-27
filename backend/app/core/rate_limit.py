"""Cross-worker sliding-window rate limiter (Redis optional + bounded in-memory fallback)."""

from __future__ import annotations

import ipaddress
import logging
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from typing import Any, Deque, Dict, Optional, Tuple

from fastapi import HTTPException, Request, status

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_MAX_MEMORY_BUCKETS = 10_000


class RateLimiter:
    """Sliding-window rate limiter sharing state via Redis when REDIS_URL is set."""

    def __init__(self, max_buckets: int = _MAX_MEMORY_BUCKETS) -> None:
        self._max_buckets = max_buckets
        self._lock = threading.Lock()
        self._events: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)
        self._last_prune = 0.0
        self._redis_client: Any = None
        self._redis_url_cached: Optional[str] = None
        self._redis_warned = False

    def _get_redis(self) -> Any:
        url = (get_settings().redis_url or "").strip()
        if not url:
            return None
        if self._redis_url_cached == url and self._redis_client is not None:
            return self._redis_client
        try:
            import redis  # type: ignore[import-not-found]

            client = redis.Redis.from_url(
                url,
                decode_responses=True,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
            self._redis_client = client
            self._redis_url_cached = url
            return client
        except Exception as exc:
            if not self._redis_warned:
                logger.warning("Redis rate limiter unavailable (%s); falling back to memory.", type(exc).__name__)
                self._redis_warned = True
            return None

    def _check_redis(
        self, r: Any, bucket: str, client_key: str, max_requests: int, window_seconds: int
    ) -> Optional[bool]:
        """Use atomic Redis sorted set for cross-worker sliding-window enforcement."""
        now = time.time()
        cutoff = now - window_seconds
        redis_key = f"ko:rl:{bucket}:{client_key}"
        member = f"{now:.6f}:{uuid.uuid4().hex[:8]}"
        try:
            pipe = r.pipeline()
            pipe.zremrangebyscore(redis_key, 0, cutoff)
            pipe.zcard(redis_key)
            pipe.zadd(redis_key, {member: now})
            pipe.expire(redis_key, window_seconds + 5)
            results = pipe.execute()
            current_count = int(results[1])
            if current_count >= max_requests:
                try:
                    r.zrem(redis_key, member)
                except Exception:
                    pass
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait before trying again.",
                    headers={"Retry-After": str(max(1, window_seconds))},
                )
            return True
        except HTTPException:
            raise
        except Exception:
            return None

    def _prune_stale_memory(self, now: float) -> None:
        """Evict empty/stale buckets periodically so memory stays bounded under flood traffic."""
        if (now - self._last_prune) < 60.0 and len(self._events) < self._max_buckets:
            return
        self._last_prune = now
        stale_keys = [k for k, q in self._events.items() if not q or (now - q[-1]) > 600.0]
        for k in stale_keys:
            self._events.pop(k, None)
        while len(self._events) > self._max_buckets:
            oldest_key = next(iter(self._events))
            self._events.pop(oldest_key, None)

    def check(self, bucket: str, client_key: str, max_requests: int, window_seconds: int) -> None:
        """Raise HTTP 429 if request rate exceeds limit inside the sliding window."""
        r = self._get_redis()
        if r is not None:
            checked = self._check_redis(r, bucket, client_key, max_requests, window_seconds)
            if checked is True:
                return

        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, client_key)

        with self._lock:
            self._prune_stale_memory(now)
            queue = self._events[key]
            while queue and queue[0] <= cutoff:
                queue.popleft()
            if len(queue) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - queue[0])) + 1)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many requests. Please wait before trying again.",
                    headers={"Retry-After": str(retry_after)},
                )
            queue.append(now)

    def reset(self) -> None:
        """Clear all rate-limit counters (intended for isolated test suites)."""
        with self._lock:
            self._events.clear()
            self._last_prune = 0.0


rate_limiter = RateLimiter()


def _parse_valid_ip(raw: str) -> Optional[str]:
    candidate = raw.strip()
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))[:45]
    except ValueError:
        return None


def get_client_ip(request: Request) -> str:
    """Resolve client IP safely from Vercel or local loopback proxy headers only.

    - On Vercel (`VERCEL=1`), trust Vercel's platform-set `x-real-ip`,
      `x-vercel-forwarded-for`, or rightmost hop of `x-forwarded-for`.
    - Everywhere else, only trust proxy headers arriving from local loopback
      (`127.0.0.1` / `::1`) so spoofed headers from direct clients are ignored.
    """
    on_vercel = os.getenv("VERCEL", "").strip() == "1"
    from_local_proxy = bool(request.client and request.client.host in {"127.0.0.1", "::1"})

    if on_vercel or from_local_proxy:
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            parsed = _parse_valid_ip(real_ip)
            if parsed:
                return parsed
        if on_vercel:
            vercel_fwd = request.headers.get("x-vercel-forwarded-for")
            if vercel_fwd:
                for hop in reversed(vercel_fwd.split(",")):
                    parsed = _parse_valid_ip(hop)
                    if parsed:
                        return parsed
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            for hop in reversed(forwarded.split(",")):
                parsed = _parse_valid_ip(hop)
                if parsed:
                    return parsed
    if request.client and request.client.host:
        return request.client.host[:45]
    return "unknown"
