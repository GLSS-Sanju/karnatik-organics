"""Cross-worker JSON cache backed by local Redis (optional) with bounded in-memory TTL fallback."""

from __future__ import annotations

import json
import logging
import threading
import time
from collections import OrderedDict
from typing import Any, Optional, Tuple

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_MAX_MEMORY_ENTRIES = 1024


class SharedCache:
    """Thread-safe public data cache supporting Redis when REDIS_URL is configured."""

    def __init__(self, max_entries: int = _MAX_MEMORY_ENTRIES) -> None:
        self._max_entries = max_entries
        self._lock = threading.Lock()
        self._mem: "OrderedDict[str, Tuple[float, str]]" = OrderedDict()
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
                logger.warning("Redis cache unavailable (%s); using bounded in-memory fallback.", type(exc).__name__)
                self._redis_warned = True
            return None

    def get_json(self, key: str) -> Optional[Any]:
        r = self._get_redis()
        if r is not None:
            try:
                raw = r.get(f"ko:cache:{key}")
                return json.loads(raw) if raw is not None else None
            except Exception:
                pass

        now = time.monotonic()
        with self._lock:
            entry = self._mem.get(key)
            if entry is None:
                return None
            expires_at, raw = entry
            if expires_at <= now:
                self._mem.pop(key, None)
                return None
            self._mem.move_to_end(key)
            return json.loads(raw)

    def set_json(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        ttl = int(ttl_seconds or get_settings().cache_ttl_public_seconds)
        raw = json.dumps(value, default=str)

        r = self._get_redis()
        if r is not None:
            try:
                r.setex(f"ko:cache:{key}", max(1, ttl), raw)
                return
            except Exception:
                pass

        expires_at = time.monotonic() + max(1, ttl)
        with self._lock:
            self._mem[key] = (expires_at, raw)
            self._mem.move_to_end(key)
            while len(self._mem) > self._max_entries:
                self._mem.popitem(last=False)

    def delete(self, *keys: str) -> None:
        if not keys:
            return
        r = self._get_redis()
        if r is not None:
            try:
                r.delete(*(f"ko:cache:{k}" for k in keys))
            except Exception:
                pass
        with self._lock:
            for k in keys:
                self._mem.pop(k, None)

    def delete_prefix(self, prefix: str) -> None:
        r = self._get_redis()
        if r is not None:
            try:
                for k in r.scan_iter(match=f"ko:cache:{prefix}*", count=200):
                    r.delete(k)
            except Exception:
                pass
        with self._lock:
            stale = [k for k in self._mem if k.startswith(prefix)]
            for k in stale:
                self._mem.pop(k, None)

    def clear(self) -> None:
        r = self._get_redis()
        if r is not None:
            try:
                for k in r.scan_iter(match="ko:cache:*", count=200):
                    r.delete(k)
            except Exception:
                pass
        with self._lock:
            self._mem.clear()


public_cache = SharedCache()
