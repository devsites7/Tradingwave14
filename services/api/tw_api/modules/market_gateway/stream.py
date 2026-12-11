"""One upstream, many visitors.

``StreamHub`` keeps a single upstream Coinbase WebSocket (crypto ticks) and a single polling loop over the gateway's
cached snapshot (everything else), and fans each change out to every subscribed visitor through a bounded queue.
Visitors never cause upstream calls of their own: N visitors cost the same upstream traffic as one.

Reconnects use jittered exponential backoff; the hub stops its upstreams 60 s after the last visitor leaves.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import random
import time
from typing import Any

from .catalog import catalog
from .models import Quote, Status
from .service import Gateway

log = logging.getLogger("tw_api.market")
COINBASE_WS = "wss://ws-feed.exchange.coinbase.com"
MAX_IDS_PER_CLIENT = 60


class Client:
    def __init__(self) -> None:
        self.ids: set[str] = set()
        self.queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=200)
        self.dropped = 0

    def offer(self, msg: dict[str, Any]) -> None:
        if self.queue.full():  # slow consumer: drop the oldest message, never block the hub
            with contextlib.suppress(asyncio.QueueEmpty):
                self.queue.get_nowait()
                self.dropped += 1
        self.queue.put_nowait(msg)


class StreamHub:
    def __init__(self, gateway: Gateway, *, poll_seconds: float = 5.0, upstream_ws: bool | None = None,
                 flush_seconds: float = 0.5) -> None:
        self.gw = gateway
        self.clients: set[Client] = set()
        self.poll_seconds = poll_seconds
        self.flush_seconds = flush_seconds
        self.upstream_ws = (os.environ.get("MARKET_STREAM_UPSTREAM_WS", "1") != "0") if upstream_ws is None else upstream_ws
        self._tasks: list[asyncio.Task[Any]] = []
        self._last_sent: dict[str, tuple[Any, ...]] = {}
        self._pending: dict[str, dict[str, Any]] = {}
        self._idle_since: float | None = None
        self.ws_state = "idle"
        self.ws_reconnects = 0
        self.ws_last_message: float | None = None
        self.crypto_products = {ins.symbols["coinbase"]: ins for ins in catalog().values() if "coinbase" in ins.symbols}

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

    def stats(self) -> dict[str, Any]:
        return {"clients": len(self.clients), "subscribed_ids": len(self.subscribed()), "upstream_ws": self.ws_state,
                "ws_reconnects": self.ws_reconnects, "ws_last_message": self.ws_last_message, "running": bool(self._tasks)}

    # ---------------------------------------------------------------- fan-out
    def publish(self, item: dict[str, Any]) -> None:
        sig = (item.get("price"), item.get("status"), item.get("change_pct"))
        if self._last_sent.get(item["id"]) == sig:
            return
        self._last_sent[item["id"]] = sig
        self._pending[item["id"]] = item

    def flush(self) -> None:
        if not self._pending:
            return
        pending, self._pending = self._pending, {}
        for c in list(self.clients):
            items = [v for k, v in pending.items() if k in c.ids]
            if items:
                c.offer({"type": "quotes", "items": items})

    # ---------------------------------------------------------------- upstreams
    def _start(self) -> None:
        loop = asyncio.get_running_loop()
        self._tasks = [loop.create_task(self._poll_loop()), loop.create_task(self._flush_loop())]
        if self.upstream_ws:
            self._tasks.append(loop.create_task(self._coinbase_loop()))

    async def stop(self) -> None:
        for t in self._tasks:
            t.cancel()
        for t in self._tasks:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await t
        self._tasks = []
        self.ws_state = "idle"

    async def _flush_loop(self) -> None:
        while True:
            await asyncio.sleep(self.flush_seconds)
            self.flush()
            if self._idle_since and time.time() - self._idle_since > 60:
                asyncio.get_running_loop().create_task(self.stop())
                return

    async def poll_once(self) -> None:
        ids = self.subscribed()
        if self.ws_state == "connected":
            ids -= {ins.id for ins in self.crypto_products.values()}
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

    def on_ticker(self, msg: dict[str, Any]) -> None:
        ins = self.crypto_products.get(str(msg.get("product_id")))
        if ins is None or msg.get("type") != "ticker":
            return
        try:
            price = float(msg["price"])
            opn = float(msg["open_24h"]) if msg.get("open_24h") else None
        except (KeyError, TypeError, ValueError):
            return
        q = Quote(id=ins.id, price=price, prev_close=opn, open=opn, high=_f(msg.get("high_24h")), low=_f(msg.get("low_24h")),
                  volume=_f(msg.get("volume_24h")), as_of=time.time(), fetched_at=time.time(), status=Status.LIVE,
                  source="Coinbase Exchange", source_url="https://exchange.coinbase.com", change_basis="24h rolling")
        if opn:
            q.change = price - opn
            q.change_pct = q.change / opn * 100
        self.gw.store(q, 10.0)
        from . import sessions

        self.publish(self.gw._decorate(ins, q, sessions.status(ins.exchange)))

    async def _coinbase_loop(self) -> None:
        try:
            from websockets.asyncio.client import connect
        except ImportError:  # pragma: no cover - older websockets
            from websockets import connect  # type: ignore[no-redef,attr-defined]
        attempt = 0
        while True:
            try:
                self.ws_state = "connecting"
                async with connect(COINBASE_WS, open_timeout=10, ping_interval=20, ping_timeout=20, max_size=2**20) as ws:
                    await ws.send(json.dumps({"type": "subscribe", "product_ids": sorted(self.crypto_products), "channels": ["ticker"]}))
                    self.ws_state = "connected"
                    attempt = 0
                    async for raw in ws:
                        self.ws_last_message = time.time()
                        with contextlib.suppress(ValueError):
                            self.on_ticker(json.loads(raw))
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                log.warning("coinbase stream disconnected: %s", type(exc).__name__)
            self.ws_state = "reconnecting"
            self.ws_reconnects += 1
            attempt += 1
            await asyncio.sleep(min(60.0, 2 ** min(attempt, 6)) * (0.8 + random.random() * 0.4))


def _f(x: Any) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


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
