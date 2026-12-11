"""Upstream HTTP with per-provider rate limiting, exponential backoff (circuit breaker) and health accounting."""

from __future__ import annotations

import asyncio
import logging
import random
import time
from typing import Any

import httpx

from .models import ProviderHealth

log = logging.getLogger("tw_api.market")
USER_AGENT = "TradingWave-MarketGateway/1.0 (+https://github.com/devsites7/Tradingwave14)"


class UpstreamError(Exception):
    pass


class ProviderClient:
    """One instance per provider. ``min_interval`` spaces calls; failures open a breaker with jittered backoff."""

    def __init__(self, name: str, *, min_interval: float = 0.0, base_backoff: float = 2.0, max_backoff: float = 300.0,
                 transport: httpx.AsyncBaseTransport | None = None, timeout: float = 8.0, clock: Any = time.time) -> None:
        self.health = ProviderHealth(name=name, configured=True)
        self._min_interval = min_interval
        self._base = base_backoff
        self._max = max_backoff
        self._transport = transport
        self._timeout = timeout
        self._clock = clock
        self._lock = asyncio.Lock()
        self._last_call = 0.0

    def available(self) -> bool:
        bu = self.health.backoff_until
        return not (bu and bu > self._clock())

    def _fail(self, msg: str, retry_after: float | None = None) -> None:
        h = self.health
        h.failures += 1
        h.errors_total += 1
        h.last_error = msg[:200]
        delay = retry_after if retry_after else min(self._max, self._base * (2 ** min(h.failures - 1, 8)))
        delay *= 1 + random.random() * 0.2
        h.backoff_until = self._clock() + delay
        h.state = "backoff"
        log.warning("market provider %s failing (%s); backing off %.0fs", h.name, h.last_error, delay)

    def _ok(self) -> None:
        h = self.health
        h.failures = 0
        h.last_error = None
        h.backoff_until = None
        h.last_success = self._clock()
        h.state = "ok"

    async def get(self, url: str, *, params: dict[str, Any] | None = None, headers: dict[str, str] | None = None,
                  expect: str = "json") -> Any:
        if not self.available():
            raise UpstreamError(f"{self.health.name}: in backoff")
        async with self._lock:
            wait = self._min_interval - (self._clock() - self._last_call)
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_call = self._clock()
        self.health.calls += 1
        t0 = time.perf_counter()
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=self._timeout,
                                         headers={"User-Agent": USER_AGENT, **(headers or {})},
                                         follow_redirects=True) as c:
                r = await c.get(url, params=params)
        except httpx.HTTPError as exc:
            self._fail(f"network: {type(exc).__name__}")
            raise UpstreamError(str(exc)) from None
        if r.status_code == 429:
            ra = r.headers.get("retry-after")
            wait = float(ra) if ra and ra.isdigit() else 60.0
            self.health.rate_limit_hits += 1
            self.health.rate_limited_until = self._clock() + wait
            self._fail("rate limited (429)", wait)
            raise UpstreamError("rate limited")
        if r.status_code >= 400:
            self._fail(f"HTTP {r.status_code}")
            raise UpstreamError(f"HTTP {r.status_code}")
        try:
            data = r.json() if expect == "json" else r.text
        except ValueError:
            self._fail("invalid JSON")
            raise UpstreamError("invalid JSON") from None
        self._ok()
        ms = (time.perf_counter() - t0) * 1000
        h = self.health
        h.latency_ms_avg = round(ms if h.latency_ms_avg is None else h.latency_ms_avg * 0.8 + ms * 0.2, 1)
        return data
