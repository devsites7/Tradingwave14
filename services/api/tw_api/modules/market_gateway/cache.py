"""Shared cache: Redis when ``REDIS_URL`` is set (shared across workers/instances), in-process memory otherwise.

Values are JSON. A Redis error never takes the gateway down: it falls back to memory and logs once per minute.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Protocol

log = logging.getLogger("tw_api.market")


class Cache(Protocol):
    backend: str

    def get(self, key: str) -> Any | None: ...
    def set(self, key: str, value: Any, ttl: float) -> None: ...


class MemoryCache:
    backend = "memory"

    def __init__(self, clock: Any = time.time, max_items: int = 5000) -> None:
        self._d: dict[str, tuple[float, str]] = {}
        self._clock = clock
        self._max = max_items

    def get(self, key: str) -> Any | None:
        hit = self._d.get(key)
        if not hit:
            return None
        exp, raw = hit
        if exp < self._clock():
            self._d.pop(key, None)
            return None
        return json.loads(raw)

    def set(self, key: str, value: Any, ttl: float) -> None:
        if len(self._d) >= self._max:
            now = self._clock()
            for k in [k for k, (e, _) in self._d.items() if e < now] or list(self._d)[: self._max // 10]:
                self._d.pop(k, None)
        self._d[key] = (self._clock() + ttl, json.dumps(value))


class RedisCache:
    backend = "redis"

    def __init__(self, url: str, prefix: str = "tw:md:") -> None:
        import redis  # dependency already declared by the API

        self._r = redis.Redis.from_url(url, socket_timeout=0.5, socket_connect_timeout=0.5)
        self._p = prefix
        self._mem = MemoryCache()
        self._last_warn = 0.0

    def _warn(self, exc: Exception) -> None:
        if time.time() - self._last_warn > 60:
            self._last_warn = time.time()
            log.warning("market cache: redis unavailable (%s); using in-memory fallback", exc)

    def get(self, key: str) -> Any | None:
        try:
            raw = self._r.get(self._p + key)
            return json.loads(raw) if raw else None
        except Exception as exc:  # noqa: BLE001
            self._warn(exc)
            return self._mem.get(key)

    def set(self, key: str, value: Any, ttl: float) -> None:
        self._mem.set(key, value, ttl)
        try:
            self._r.set(self._p + key, json.dumps(value), px=max(1, int(ttl * 1000)))
        except Exception as exc:  # noqa: BLE001
            self._warn(exc)


def make_cache(redis_url: str | None) -> Cache:
    if redis_url:
        try:
            return RedisCache(redis_url)
        except Exception as exc:  # noqa: BLE001
            log.warning("market cache: cannot init redis (%s); memory cache in use", exc)
    return MemoryCache()
