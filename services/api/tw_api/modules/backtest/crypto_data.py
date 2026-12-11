"""Real historical candles for crypto backtests, from the exchanges' public REST APIs (no key, no subscription).

* ``COINBASE:*`` -> Coinbase Exchange ``GET /products/{id}/candles``: at most 300 candles per request, so a range
  is fetched page by page; native granularities 1m/5m/15m/1h/6h/1d, others aggregated from a finer native one.
* ``KRAKEN:*``  -> Kraken ``GET /0/public/OHLC``: returns only the most recent ~720 candles of an interval and
  cannot page further back. A range older than that is refused with a clear error; it is never padded.

Rules: one series = one exchange (instruments are venue-pinned, nothing is blended or back-filled from another
venue); no candle is invented (intervals without trades, which Coinbase omits, stay missing and are counted in
``missing_intervals``); only *closed* candles are used. Times are UTC and ``1d`` is one UTC calendar day.

Uses the market gateway's own ``ProviderClient`` instances (same User-Agent, rate spacing and back-off), so
backtests and the public ``/market/bars`` endpoint share one rate budget per exchange. Closed candles never change,
so they are cached in memory by (exchange, product, granularity) with the time ranges already covered; a repeat or
overlapping run only fetches what is missing.
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any

from wave_core.bars import CRYPTO_TIMEFRAME_SECONDS, Bars, bars_from_exchange_candles
from wave_core.instruments import Instrument

from ..market_gateway.http import ProviderClient, UpstreamError
from ..market_gateway.models import Bar
from ..market_gateway.providers.base import resample
from ..market_gateway.providers.crypto import CB, KR

log = logging.getLogger("tw_api.backtest.crypto")

Candle = tuple[int, float, float, float, float, float]  # (open_time_utc, o, h, l, c, v)

CB_PAGE = 300  # Coinbase Exchange: max candles per request
KRAKEN_WINDOW = 720  # Kraken OHLC: most recent candles available per interval
MAX_PAGES = 400  # per load; ~120k native candles (e.g. ~83 days of 1m)
RATE_LIMIT_RETRIES = 2
MAX_RETRY_WAIT = 15.0
# Exchanges can publish the newest closed candle a little late; ranges this close to "now" are used but not
# marked complete in the cache, so a later run re-checks them instead of trusting a possibly short page.
SETTLE_SECONDS = 300

# backtest timeframe (seconds) -> native granularity it is built from
_CB_NATIVE = {60: 60, 180: 60, 300: 300, 600: 300, 900: 900, 1800: 900, 3600: 3600, 14400: 3600, 86400: 86400}
_KR_NATIVE = {60: 60, 180: 60, 300: 300, 600: 300, 900: 900, 1800: 1800, 3600: 3600, 14400: 14400, 86400: 86400}
VENUES = {"COINBASE": ("coinbase", "Coinbase Exchange"), "KRAKEN": ("kraken", "Kraken")}


class CryptoDataError(ValueError):
    """The request cannot be served as asked (HTTP 422): range too old for the venue, too long, empty..."""

    status_code = 422


class CryptoDataUnavailable(CryptoDataError):
    """The exchange could not be reached / rate limited / returned an error (HTTP 503). Nothing is substituted."""

    status_code = 503


def _iso(t: int) -> str:
    return datetime.fromtimestamp(t, UTC).isoformat().replace("+00:00", "Z")


# --------------------------------------------------------------------------------------- cache


@dataclass
class _Series:
    candles: dict[int, Candle] = field(default_factory=dict)
    covered: list[tuple[int, int]] = field(default_factory=list)  # merged [a, b) ranges known complete

    def add(self, a: int, b: int, rows: list[Candle], cover_to: int | None = None) -> None:
        """Store rows in [a, b) and mark [a, min(b, cover_to)) as complete."""
        for r in rows:
            if a <= r[0] < b:
                self.candles[r[0]] = r
        b = min(b, cover_to) if cover_to is not None else b
        if b <= a:
            return
        spans = sorted([*self.covered, (a, b)])
        merged: list[tuple[int, int]] = []
        for s, e in spans:
            if merged and s <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], e))
            else:
                merged.append((s, e))
        self.covered = merged

    def missing(self, a: int, b: int) -> list[tuple[int, int]]:
        out, cur = [], a
        for s, e in self.covered:
            if e <= cur or s >= b:
                continue
            if s > cur:
                out.append((cur, min(s, b)))
            cur = max(cur, e)
            if cur >= b:
                break
        if cur < b:
            out.append((cur, b))
        return out

    def covers(self, a: int, b: int) -> bool:
        return not self.missing(a, b)

    def slice(self, a: int, b: int) -> list[Candle]:
        return [self.candles[t] for t in sorted(self.candles) if a <= t < b]


class CandleCache:
    """In-process store of *closed* exchange candles. LRU over series; bounded by total candle count."""

    def __init__(self, max_candles: int = 2_000_000) -> None:
        self._series: OrderedDict[tuple[str, str, int], _Series] = OrderedDict()
        self._max = max_candles
        self._lock = threading.Lock()

    def series(self, key: tuple[str, str, int]) -> _Series:
        with self._lock:
            s = self._series.get(key)
            if s is None:
                s = self._series[key] = _Series()
            self._series.move_to_end(key)
            while sum(len(x.candles) for x in self._series.values()) > self._max and len(self._series) > 1:
                self._series.popitem(last=False)
            return s

    def clear(self) -> None:
        with self._lock:
            self._series.clear()


# --------------------------------------------------------------------------------------- loader


@dataclass
class LoadInfo:
    requests: int = 0
    cache: str = "miss"  # "hit" | "partial" | "miss"


class CryptoBarLoader:
    def __init__(self, coinbase: ProviderClient | None = None, kraken: ProviderClient | None = None,
                 cache: CandleCache | None = None, clock: Any = time.time) -> None:
        self._coinbase = coinbase
        self._kraken = kraken
        self.cache = cache or CandleCache()
        self.clock = clock

    # The gateway's clients carry the shared per-exchange rate spacing and back-off.
    def _client(self, venue: str) -> ProviderClient:
        mine = self._coinbase if venue == "coinbase" else self._kraken
        if mine is not None:
            return mine
        try:
            from ..market_gateway.service import get_gateway

            p = get_gateway().provider(venue)
            c = getattr(p, "client", None)
            if isinstance(c, ProviderClient):
                return c
        except Exception:  # noqa: BLE001 - fall back to a private client with the same settings
            log.warning("market gateway unavailable; using a private %s client", venue)
        c = ProviderClient(venue, min_interval=0.12 if venue == "coinbase" else 1.0)
        if venue == "coinbase":
            self._coinbase = c
        else:
            self._kraken = c
        return c

    async def _get(self, client: ProviderClient, url: str, params: dict[str, Any], info: LoadInfo) -> Any:
        for attempt in range(RATE_LIMIT_RETRIES + 1):
            try:
                info.requests += 1
                return await client.get(url, params=params)
            except UpstreamError as exc:
                h = client.health
                wait = (h.backoff_until or 0) - client._clock()
                retryable = attempt < RATE_LIMIT_RETRIES and 0 < wait <= MAX_RETRY_WAIT
                if not retryable:
                    raise CryptoDataUnavailable(
                        f"{client.health.name} is not answering right now ({exc}); no data was substituted. Try again shortly."
                    ) from None
                await asyncio.sleep(wait)
        raise CryptoDataUnavailable(f"{client.health.name} kept rate limiting the request")  # pragma: no cover

    def window(self, timeframe: str, start: date, end: date) -> tuple[int, int, int]:
        """(tf_seconds, a, b): UTC [start 00:00, end+1 00:00) capped at the last *closed* bar boundary."""
        if timeframe not in CRYPTO_TIMEFRAME_SECONDS:
            raise CryptoDataError(f"timeframe must be one of {', '.join(CRYPTO_TIMEFRAME_SECONDS)}")
        if end < start:
            raise CryptoDataError("start must be on or before end")
        sec = CRYPTO_TIMEFRAME_SECONDS[timeframe]
        a = int(datetime(start.year, start.month, start.day, tzinfo=UTC).timestamp())
        e = end + timedelta(days=1)
        b = int(datetime(e.year, e.month, e.day, tzinfo=UTC).timestamp())
        now = int(self.clock())
        b = min(b, now - now % sec)
        if b <= a:
            raise CryptoDataError("no closed bars in the requested range yet")
        return sec, a, b

    async def load(self, inst: Instrument, timeframe: str, start: date, end: date) -> tuple[Bars, LoadInfo]:
        if not inst.is_crypto or inst.exchange not in VENUES or not inst.product:
            raise CryptoDataError(f"{inst.symbol} has no real exchange data source")
        venue, venue_label = VENUES[inst.exchange]
        sec, a, b = self.window(timeframe, start, end)
        info = LoadInfo()
        if venue == "coinbase":
            native = _CB_NATIVE[sec]
            rows = await self._coinbase_range(inst.product, native, a, b, info)
            endpoint = f"{CB}/products/{inst.product}/candles"
        else:
            native = _KR_NATIVE[sec]
            rows = await self._kraken_range(inst, native, sec, a, b, info)
            endpoint = f"{KR}/OHLC?pair={inst.product}"
        expected_native = (b - a) // native
        missing = expected_native - len(rows)
        if native != sec:
            agg = resample([Bar(r[0], r[1], r[2], r[3], r[4], r[5]) for r in rows], sec)
            rows = [(x.t, x.o, x.h, x.l, x.c, x.v) for x in agg]
        if not rows:
            raise CryptoDataError(f"{venue_label} returned no candles for {inst.product} in the requested range")
        meta = {
            "source": f"{venue}_public_rest",
            "provider": venue,
            "exchange": inst.exchange,
            "venue": venue_label,
            "product": inst.product,
            "endpoint": endpoint,
            "timezone": "UTC",
            "native_granularity_s": native,
            "first_bar": _iso(rows[0][0]),
            "last_bar": _iso(rows[-1][0]),
            "bar_count": len(rows),
            "missing_intervals": max(0, missing),
        }
        try:
            bars = bars_from_exchange_candles(rows, timeframe, meta)
        except ValueError as exc:
            raise CryptoDataUnavailable(f"{venue_label} returned unusable candles: {exc}") from None
        return bars, info

    # ---- Coinbase Exchange: paged, 300 per request -----------------------------------------
    async def _coinbase_range(self, product: str, gran: int, a: int, b: int, info: LoadInfo) -> list[Candle]:
        series = self.cache.series(("COINBASE", product, gran))
        gaps = series.missing(a, b)
        pages = sum(-(-(e - s) // (gran * CB_PAGE)) for s, e in gaps)
        if pages > MAX_PAGES:
            raise CryptoDataError(
                f"range needs {pages} Coinbase requests (max {MAX_PAGES} per run); narrow the dates or use a larger timeframe"
            )
        info.cache = "hit" if not gaps else ("miss" if gaps == [(a, b)] else "partial")
        settle = int(self.clock()) - SETTLE_SECONDS
        client = self._client("coinbase")
        for s, e in gaps:
            cur = s
            while cur < e:
                page_end = min(cur + gran * CB_PAGE, e)
                data = await self._get(client, f"{CB}/products/{product}/candles",
                                       {"granularity": gran, "start": _iso(cur), "end": _iso(page_end - gran)}, info)
                if not isinstance(data, list):
                    raise CryptoDataUnavailable(f"Coinbase Exchange returned an unexpected payload: {str(data)[:120]}")
                # rows: [time, low, high, open, close, volume], newest first
                rows = [(int(r[0]), float(r[3]), float(r[2]), float(r[1]), float(r[4]), float(r[5])) for r in data]
                series.add(cur, page_end, rows, cover_to=settle - gran)
                cur = page_end
        return series.slice(a, b)

    # ---- Kraken: one request, most recent ~720 candles only -------------------------------
    async def _kraken_range(self, inst: Instrument, gran: int, sec: int, a: int, b: int, info: LoadInfo) -> list[Candle]:
        assert inst.product
        series = self.cache.series(("KRAKEN", inst.product, gran))
        if series.covers(a, b):
            info.cache = "hit"
            return series.slice(a, b)
        client = self._client("kraken")
        d = await self._get(client, f"{KR}/OHLC", {"pair": inst.product, "interval": gran // 60}, info)
        if not isinstance(d, dict) or d.get("error"):
            raise CryptoDataUnavailable(f"Kraken returned an error: {(d or {}).get('error') if isinstance(d, dict) else d}")
        raw = next((v for k, v in (d.get("result") or {}).items() if k != "last"), None)
        if not raw:
            raise CryptoDataUnavailable(f"Kraken returned no OHLC rows for {inst.product}")
        # rows: [time, open, high, low, close, vwap, volume, count], oldest first; the last one is still forming
        now = int(self.clock())
        closed_end = now - now % gran
        rows = [(int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[6])) for r in raw]
        rows = [r for r in rows if r[0] + gran <= closed_end]
        if not rows:
            raise CryptoDataUnavailable("Kraken returned no closed candles")
        earliest = rows[0][0]
        series.add(earliest, rows[-1][0] + gran, rows, cover_to=now - SETTLE_SECONDS - gran)
        info.cache = "miss"
        if series.covers(a, b):
            return series.slice(a, b)
        if a >= earliest:
            if rows[-1][0] + gran >= b:  # complete but too recent to mark settled in the cache
                return [r for r in rows if a <= r[0] < b]
            raise CryptoDataUnavailable(
                f"Kraken has only published {inst.product} candles up to {_iso(rows[-1][0] + gran)}; try again shortly"
            )
        first_full = -(-earliest // sec) * sec  # first complete bucket of the requested timeframe
        first_day = datetime.fromtimestamp(first_full, UTC)
        next_day = (first_day + timedelta(days=0 if first_day.time() == datetime.min.time() else 1)).date()
        tf = next(k for k, v in CRYPTO_TIMEFRAME_SECONDS.items() if v == sec)
        raise CryptoDataError(
            f"Kraken's public OHLC API only serves the most recent ~{KRAKEN_WINDOW} candles per interval; for "
            f"{inst.symbol} {tf} the oldest available bar is {_iso(first_full)}, but the requested range starts "
            f"{_iso(a)}. Choose a start date on or after {next_day.isoformat()} (no older Kraken data is padded "
            f"or substituted). Coinbase Exchange pages further back, but it is a different venue."
        )


_loader: CryptoBarLoader | None = None


def get_loader() -> CryptoBarLoader:
    global _loader
    if _loader is None:
        _loader = CryptoBarLoader()
    return _loader


def set_loader(loader: CryptoBarLoader | None) -> None:
    global _loader
    _loader = loader
