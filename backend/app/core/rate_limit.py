"""Thread-safe sliding-window rate limiter for authentication and public endpoints."""

import ipaddress
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple

from fastapi import HTTPException, Request, status


class RateLimiter:
    """In-memory sliding-window rate limiter keyed by endpoint bucket and client IP."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)

    def check(self, bucket: str, client_key: str, max_requests: int, window_seconds: int) -> None:
        """Raise HTTP 429 if request rate exceeds limit inside the sliding window."""
        now = time.monotonic()
        cutoff = now - window_seconds
        key = (bucket, client_key)

        with self._lock:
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
    """Resolve client IP safely from local proxy headers without trusting spoofed left hops."""
    if request.client and request.client.host in {"127.0.0.1", "::1"}:
        # Prefer X-Real-IP set by Nginx (`$remote_addr`), or the rightmost proxy-appended hop
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            parsed = _parse_valid_ip(real_ip)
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
