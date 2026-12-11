"""One upstream per provider, many visitors.

``StreamHub`` keeps exactly one upstream WebSocket per live provider (Coinbase Exchange ``ws-feed`` and Kraken
WebSocket v2) plus a single polling loop over the gateway's cached snapshot for everything that has no stream, and fans
each change out to every subscribed visitor through a bounded queue. Visitors never cause upstream calls of their own:
N visitors cost the same upstream traffic as one.

Per feed it tracks connection state, heartbeats (a silent socket is torn down and reconnected), reconnect count,
message / error counts and feed latency (exchange timestamp -> receipt). Reconnects use jittered exponential backoff.

Exchange identity is never lost:

* ``BTCUSD@COINBASE`` / ``BTCUSD@KRAKEN`` always carry that one exchange's prices;
* ``BTCUSD`` carries the PRIMARY healthy exchange (Coinbase, then Kraken). The two are equivalent instruments (spot
  BTC quoted in USD), and every message names the exchange (``provider`` / ``venue``), so a switch is visible. Prices
  from two exchanges are never blended into one quote or one candle.

Trades are folded into 1-minute OHLCV candles per stream (``CandleBuilder``) and pushed as ``bars`` messages, so charts
update their last candle from real trades between REST refreshes.

The hub stops its upstreams 60 s after the last visitor leaves.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import random
import time
from collections.abc import Awaitable, Callable
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Any

from . import sessions
from .catalog import Instrument, catalog, venue_instrument
from .models import Bar, Quote, Status
from .service import Gateway

log = logging.getLogger("tw_api.market")
COINBASE_WS = "wss://ws-feed.exchange.coinbase.com"
KRAKEN_WS = "wss://ws.kraken.com/v2"
MAX_IDS_PER_CLIENT = 60
HEARTBEAT_TIMEOUT = float(os.environ.get("MARKET_STREAM_HEARTBEAT_TIMEOUT", "30"))
PRIMARY_STALE_AFTER = 30.0          # seconds without a message before the canonical id fails over
CANDLE_KEEP = 240                    # 1-minute candles kept per stream


def _f(x: Any) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _ts(s: Any) -> float | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(str(s)).timestamp()
    except ValueError:
        return None


@dataclass
class Tick:
    """One normalised message from an exchange: a trade and/or a 24h ticker update for one product."""
    base_id: str                 # canonical catalogue id (BTCUSD)
    price: float
    ts: float                    # exchange timestamp (unix seconds); receipt time when the exchange sends none
    size: float | None = None    # trade size (None for a ticker-only update)
    open_24h: float | None = None
    high_24h: float | None = None
    low_24h: float | None = None
    volume_24h: float | None = None
    is_trade: bool = True
    has_ticker: bool = True


# ------------------------------------------------------------------------------------------------ candles
class CandleBuilder:
    """Folds trades into 1-minute OHLCV candles. Out-of-order trades older than the last candle are ignored."""

    def __init__(self, keep: int = CANDLE_KEEP) -> None:
        self.keep = keep
        self.bars: dict[str, list[Bar]] = {}

    def add(self, key: str, price: float, size: float, ts: float) -> Bar | None:
        t = int(ts) - int(ts) % 60
        rows = self.bars.setdefault(key, [])
        if rows and t < rows[-1].t:
            return None
        if rows and rows[-1].t == t:
            b = rows[-1]
            b.h, b.l, b.c, b.v = max(b.h, price), min(b.l, price), price, b.v + size
        else:
            b = Bar(t, price, price, price, price, size)
            rows.append(b)
            if len(rows) > self.keep:
                del rows[: len(rows) - self.keep]
        return b

    def get(self, key: str) -> list[Bar]:
        return list(self.bars.get(key, []))


# ------------------------------------------------------------------------------------------------ feeds
Connector = Callable[[str], Any]    # returns an async context manager yielding an object with send()/recv()


def default_connector(url: str) -> Any:
    try:
        from websockets.asyncio.client import connect
    except ImportError:  # pragma: no cover - older websockets
        from websockets import connect  # type: ignore[no-redef,attr-defined]
    kw: dict[str, Any] = {}
    proxy = os.environ.get("MARKET_STREAM_WS_PROXY", "").strip()
    if proxy:   # "none" disables any system proxy for exchange sockets; anything else is a proxy URL
        kw["proxy"] = None if proxy.lower() == "none" else proxy
    return connect(url, open_timeout=10, ping_interval=20, ping_timeout=20, max_size=2**21, **kw)


@dataclass
class FeedStats:
    state: str = "idle"              # idle / connecting / connected / reconnecting / disabled
    connected_since: float | None = None
    last_message: float | None = None
    last_heartbeat: float | None = None
    reconnects: int = 0
    messages: int = 0
    errors: int = 0
    heartbeat_timeouts: int = 0
    last_error: str | None = None
    latency_ms_avg: float | None = None


class Feed:
    provider = "base"
    label = "Feed"
    url = ""

    def __init__(self, products: dict[str, Instrument]) -> None:
        self.products = products        # venue symbol -> canonical instrument
        self.stats = FeedStats()

    def subscribe_messages(self) -> list[dict[str, Any]]:
        raise NotImplementedError

    def parse(self, msg: Any, received: float) -> list[Tick]:
        raise NotImplementedError

    def healthy(self, now: float) -> bool:
        s = self.stats
        return s.state == "connected" and s.last_message is not None and now - s.last_message < PRIMARY_STALE_AFTER

    def _latency(self, exch_ts: float | None, received: float) -> None:
        if exch_ts is None:
            return
        ms = max(0.0, (received - exch_ts) * 1000)
        if ms > 120_000:   # clock skew / replayed message: ignore
            return
        s = self.stats
        s.latency_ms_avg = round(ms if s.latency_ms_avg is None else s.latency_ms_avg * 0.9 + ms * 0.1, 1)


class CoinbaseFeed(Feed):
    provider = "coinbase"
    label = "Coinbase Exchange"
    url = COINBASE_WS

    def subscribe_messages(self) -> list[dict[str, Any]]:
        ids = sorted(self.products)
        return [{"type": "subscribe", "product_ids": ids, "channels": ["ticker", "heartbeat"]}]

    def parse(self, msg: Any, received: float) -> list[Tick]:
        if not isinstance(msg, dict):
            return []
        typ = msg.get("type")
        if typ == "heartbeat":
            self.stats.last_heartbeat = received
            return []
        if typ == "error":
            self.stats.errors += 1
            self.stats.last_error = str(msg.get("message") or msg.get("reason") or "error")[:200]
            return []
        if typ != "ticker":
            return []
        ins = self.products.get(str(msg.get("product_id")))
        price = _f(msg.get("price"))
        if ins is None or price is None:
            return []
        ts = _ts(msg.get("time"))
        self._latency(ts, received)
        size = _f(msg.get("last_size"))
        return [Tick(ins.id, price, ts or received, size, _f(msg.get("open_24h")), _f(msg.get("high_24h")), _f(msg.get("low_24h")),
                     _f(msg.get("volume_24h")), is_trade=size is not None)]


class KrakenFeed(Feed):
    """Kraken WebSocket v2: ``ticker`` (24h stats, rolling) + ``trade`` (prints, for candles) + ``heartbeat``."""
    provider = "kraken"
    label = "Kraken"
    url = KRAKEN_WS

    def subscribe_messages(self) -> list[dict[str, Any]]:
        syms = sorted(self.products)
        return [{"method": "subscribe", "params": {"channel": "ticker", "symbol": syms}},
                {"method": "subscribe", "params": {"channel": "trade", "symbol": syms, "snapshot": False}}]

    def parse(self, msg: Any, received: float) -> list[Tick]:
        if not isinstance(msg, dict):
            return []
        ch = msg.get("channel")
        if ch == "heartbeat":
            self.stats.last_heartbeat = received
            return []
        if msg.get("method") == "subscribe" and msg.get("success") is False:
            self.stats.errors += 1
            self.stats.last_error = str(msg.get("error") or "subscribe failed")[:200]
            return []
        out: list[Tick] = []
        if ch == "ticker":
            for row in msg.get("data") or []:
                ins = self.products.get(str(row.get("symbol")))
                last, chg = _f(row.get("last")), _f(row.get("change"))
                if ins is None or last is None:
                    continue
                out.append(Tick(ins.id, last, received, None, (last - chg) if chg is not None else None, _f(row.get("high")),
                                _f(row.get("low")), _f(row.get("volume")), is_trade=False))
        elif ch == "trade":
            for row in msg.get("data") or []:
                ins = self.products.get(str(row.get("symbol")))
                price, qty = _f(row.get("price")), _f(row.get("qty"))
                if ins is None or price is None or qty is None:
                    continue
                ts = _ts(row.get("timestamp"))
                self._latency(ts, received)
                out.append(Tick(ins.id, price, ts or received, qty, is_trade=True, has_ticker=False))
        return out


# ------------------------------------------------------------------------------------------------ visitors
class Client:
    def __init__(self, ip: str | None = None) -> None:
        self.ids: set[str] = set()
        self.queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=200)
        self.dropped = 0
        self.ip = ip

    def offer(self, msg: dict[str, Any]) -> None:
        if self.queue.full():  # slow consumer: drop the oldest message, never block the hub
            with contextlib.suppress(asyncio.QueueEmpty):
                self.queue.get_nowait()
                self.dropped += 1
        self.queue.put_nowait(msg)


# ------------------------------------------------------------------------------------------------ hub
class StreamHub:
    def __init__(self, gateway: Gateway, *, poll_seconds: float = 5.0, upstream_ws: bool | None = None,
                 flush_seconds: float = 0.5, connector: Connector | None = None, heartbeat_timeout: float = HEARTBEAT_TIMEOUT,
                 clock: Callable[[], float] = time.time) -> None:
        self.gw = gateway
        self.clients: set[Client] = set()
        self.poll_seconds = poll_seconds
        self.flush_seconds = flush_seconds
        self.upstream_ws = (os.environ.get("MARKET_STREAM_UPSTREAM_WS", "1") != "0") if upstream_ws is None else upstream_ws
        self.connector = connector or default_connector
        self.heartbeat_timeout = heartbeat_timeout
        self.clock = clock
        self._tasks: list[asyncio.Task[Any]] = []
        self._last_sent: dict[str, tuple[Any, ...]] = {}
        self._pending: dict[str, dict[str, Any]] = {}
        self._pending_bars: dict[str, dict[str, Any]] = {}
        self._idle_since: float | None = None
        self.candles = CandleBuilder()
        cat = catalog()
        self.feeds: list[Feed] = [
            CoinbaseFeed({ins.symbols["coinbase"]: ins for ins in cat.values() if "coinbase" in ins.symbols}),
            KrakenFeed({ins.symbols["kraken_ws"]: ins for ins in cat.values() if "kraken_ws" in ins.symbols}),
        ]
        self.base: dict[str, Instrument] = {i.id: i for f in self.feeds for i in f.products.values()}
        self.active: dict[str, str | None] = {}     # canonical id -> provider currently feeding it

    # ---------------------------------------------------------------- compatibility (older callers / tests)
    @property
    def ws_state(self) -> str:
        return self.feeds[0].stats.state

    @property
    def ws_reconnects(self) -> int:
        return sum(f.stats.reconnects for f in self.feeds)

    @property
    def crypto_products(self) -> dict[str, Instrument]:
        return self.feeds[0].products

    # ---------------------------------------------------------------- client side
    def add(self, c: Client) -> None:
        self.clients.add(c)
        self._idle_since = None
        if not self._tasks:
            self._start()

    def remove(self, c: Client) -> None:
        self.clients.discard(c)
        if not self.clients:
            self._idle_since = time.time()

    def subscribed(self) -> set[str]:
        out: set[str] = set()
        for c in self.clients:
            out |= c.ids
        return out

    def clients_from(self, ip: str | None) -> int:
        return sum(1 for c in self.clients if c.ip == ip)

    def feed(self, provider: str) -> Feed | None:
        return next((f for f in self.feeds if f.provider == provider), None)

    def stats(self) -> dict[str, Any]:
        return {"clients": len(self.clients), "subscribed_ids": len(self.subscribed()), "upstream_ws": self.ws_state,
                "ws_reconnects": self.ws_reconnects, "ws_last_message": self.feeds[0].stats.last_message, "running": bool(self._tasks),
                "dropped_messages": sum(c.dropped for c in self.clients),
                "feeds": {f.provider: {"label": f.label, "url": f.url, "products": sorted(f.products), **asdict(f.stats),
                                       "healthy": f.healthy(self.clock())} for f in self.feeds},
                "primary": dict(self.active)}

    # ---------------------------------------------------------------- fan-out
    def publish(self, item: dict[str, Any]) -> None:
        sig = (item.get("price"), item.get("status"), item.get("change_pct"), item.get("provider"))
        if self._last_sent.get(item["id"]) == sig:
            return
        self._last_sent[item["id"]] = sig
        self._pending[item["id"]] = item

    def publish_bar(self, id_: str, bar: Bar, provider: str, venue: str) -> None:
        self._pending_bars[id_] = {"id": id_, "tf": "1m", "provider": provider, "venue": venue, **asdict(bar)}

    def flush(self) -> None:
        if not self._pending and not self._pending_bars:
            return
        pending, self._pending = self._pending, {}
        bars, self._pending_bars = self._pending_bars, {}
        for c in list(self.clients):
            items = [v for k, v in pending.items() if k in c.ids]
            if items:
                c.offer({"type": "quotes", "items": items})
            b = [v for k, v in bars.items() if k in c.ids]
            if b:
                c.offer({"type": "bars", "items": b})

    # ---------------------------------------------------------------- primary selection (equivalent instruments only)
    def primary_for(self, base_id: str) -> Feed | None:
        now = self.clock()
        for f in self.feeds:
            ins = self.base.get(base_id)
            if ins is None or not any(p.id == base_id for p in f.products.values()):
                continue
            if f.healthy(now) and self.gw.policy.public_ok(f.provider):
                return f
        return None

    def on_tick(self, feed: Feed, t: Tick) -> None:
        if not self.gw.policy.public_ok(feed.provider):
            return
        ins = self.base.get(t.base_id)
        if ins is None:
            return
        venue_key = f"{ins.id}@{feed.provider.upper()}"
        pinned = venue_instrument(ins, feed.provider.upper())
        targets: list[tuple[str, Instrument]] = [(venue_key, pinned)] if pinned else []
        primary = self.primary_for(ins.id)
        if primary is feed:
            if self.active.get(ins.id) not in (None, feed.provider):
                log.warning("market stream: primary exchange for %s is now %s", ins.id, feed.label)
            self.active[ins.id] = feed.provider
            targets.append((ins.id, ins))
        if t.is_trade and t.size is not None:
            bar = self.candles.add(venue_key, t.price, t.size, t.ts)
            if bar is not None:
                for tid, _ in targets:
                    self.publish_bar(tid, bar, feed.provider, feed.label)
        if not t.has_ticker and self.gw.cache.get(f"q:{venue_key}") is None:
            return    # a bare trade before the first ticker: no 24h context yet, candles only
        for tid, tins in targets:
            prev = self.gw.cache.get(f"q:{tid}") or {}
            same_src = prev.get("provider") == feed.provider
            opn = t.open_24h if t.open_24h is not None else (prev.get("open") if same_src else None)
            q = Quote(id=tid, price=t.price, prev_close=opn, open=opn,
                      high=t.high_24h if t.high_24h is not None else (prev.get("high") if same_src else None),
                      low=t.low_24h if t.low_24h is not None else (prev.get("low") if same_src else None),
                      volume=t.volume_24h if t.volume_24h is not None else (prev.get("volume") if same_src else None),
                      as_of=t.ts, fetched_at=self.clock(), status=Status.LIVE, source=feed.label,
                      source_url="https://exchange.coinbase.com" if feed.provider == "coinbase" else "https://www.kraken.com",
                      change_basis="24h rolling", provider=feed.provider, venue=feed.label)
            if q.high is not None and t.price > q.high:
                q.high = t.price
            if q.low is not None and t.price < q.low:
                q.low = t.price
            if opn:
                q.change = t.price - opn
                q.change_pct = q.change / opn * 100
            self.gw.store(q, 10.0)
            self.publish(self.gw._decorate(tins, q, sessions.status(tins.exchange)))

    # ---------------------------------------------------------------- legacy entry point (Coinbase ticker dict)
    def on_ticker(self, msg: dict[str, Any]) -> None:
        f = self.feeds[0]
        now = self.clock()
        if f.stats.state != "connected":
            f.stats.state, f.stats.last_message = "connected", now
        for t in f.parse(msg, now):
            self.on_tick(f, t)

    # ---------------------------------------------------------------- upstreams
    def _start(self) -> None:
        loop = asyncio.get_running_loop()
        self._tasks = [loop.create_task(self._poll_loop()), loop.create_task(self._flush_loop())]
        if self.upstream_ws:
            for f in self.feeds:
                self._tasks.append(loop.create_task(self.run_feed(f)))

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        for t in self._tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await t
        self._tasks = []
        for f in self.feeds:
            f.stats.state = "idle"

    async def _flush_loop(self) -> None:
        while True:
            await asyncio.sleep(self.flush_seconds)
            self.flush()
            if self._idle_since and time.time() - self._idle_since > 60:
                asyncio.get_running_loop().create_task(self.stop())
                return

    def streamed_ids(self) -> set[str]:
        """Ids currently fed by a healthy exchange stream (no REST polling needed for them)."""
        now = self.clock()
        out: set[str] = set()
        for f in self.feeds:
            if f.healthy(now) and self.gw.policy.public_ok(f.provider):
                for ins in f.products.values():
                    out.add(f"{ins.id}@{f.provider.upper()}")
                    if self.primary_for(ins.id) is f:
                        out.add(ins.id)
        return out

    async def poll_once(self) -> None:
        ids = self.subscribed() - self.streamed_ids()
        if not ids:
            return
        snap = await self.gw.snapshot(sorted(ids))
        for item in snap["items"]:
            self.publish(item)

    async def _poll_loop(self) -> None:
        while True:
            try:
                await self.poll_once()
            except Exception as exc:  # noqa: BLE001 - keep streaming through transient failures
                log.warning("market stream poll failed: %s", exc)
            await asyncio.sleep(self.poll_seconds)

    def backoff(self, attempt: int) -> float:
        return min(60.0, 2 ** min(attempt, 6)) * (0.8 + random.random() * 0.4)

    async def run_feed(self, feed: Feed, *, max_attempts: int | None = None,
                       sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep) -> None:
        """Connect, subscribe, read with a heartbeat watchdog; reconnect with jittered exponential backoff."""
        attempt = 0
        tries = 0
        s = feed.stats
        while max_attempts is None or tries < max_attempts:
            tries += 1
            if not self.gw.policy.public_ok(feed.provider):
                s.state = "disabled"
                await sleep(10.0)
                continue
            try:
                s.state = "connecting"
                async with self.connector(feed.url) as ws:
                    for m in feed.subscribe_messages():
                        await ws.send(json.dumps(m))
                    s.state, s.connected_since = "connected", self.clock()
                    attempt = 0
                    while True:
                        try:
                            raw = await asyncio.wait_for(ws.recv(), timeout=self.heartbeat_timeout)
                        except TimeoutError:
                            s.heartbeat_timeouts += 1
                            raise ConnectionError(f"no message or heartbeat for {self.heartbeat_timeout:.0f}s") from None
                        now = self.clock()
                        s.last_message = now
                        s.messages += 1
                        try:
                            msg = json.loads(raw)
                        except ValueError:
                            s.errors += 1
                            continue
                        for t in feed.parse(msg, now):
                            self.on_tick(feed, t)
                        if not self.gw.policy.public_ok(feed.provider):
                            break
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                s.errors += 1
                s.last_error = f"{type(exc).__name__}: {exc}"[:200]
                log.warning("%s stream disconnected: %s", feed.label, s.last_error)
            s.state = "reconnecting"
            s.reconnects += 1
            attempt += 1
            await sleep(self.backoff(attempt))


_hub: StreamHub | None = None


def get_hub(gw: Gateway) -> StreamHub:
    global _hub
    if _hub is None or _hub.gw is not gw:
        _hub = StreamHub(gw)
    return _hub


def reset_hub() -> None:
    global _hub
    _hub = None


MAX_IDS = MAX_IDS_PER_CLIENT
__all__ = ["MAX_IDS", "CandleBuilder", "Client", "CoinbaseFeed", "KrakenFeed", "StreamHub", "Tick", "get_hub", "reset_hub"]
