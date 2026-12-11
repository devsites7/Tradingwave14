"""Public market-intelligence API (no auth): snapshot, bars, movers, news, calendar, sessions, health and stream."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import time
from typing import Any

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
    Response,
    WebSocket,
    WebSocketDisconnect,
)

from . import sessions
from .catalog import OVERVIEW, TICKER_IDS, VENUES, catalog
from .providers.base import TF_SECONDS
from .service import get_gateway
from .stream import MAX_IDS, Client, get_hub

router = APIRouter(tags=["market_gateway"])
MAX_CLIENTS = int(os.environ.get("MARKET_STREAM_MAX_CLIENTS", "2000"))
MAX_PER_IP = int(os.environ.get("MARKET_STREAM_MAX_PER_IP", "8"))
PRESETS = {"ticker": TICKER_IDS, "overview": [i for ids in OVERVIEW.values() for i in ids]}


def _cache(resp: Response, seconds: int) -> None:
    resp.headers["Cache-Control"] = f"public, max-age={seconds}, stale-while-revalidate={seconds * 4}"


def _ids(ids: str | None, preset: str | None) -> list[str]:
    out: list[str] = []
    if preset:
        if preset not in PRESETS:
            raise HTTPException(422, f"preset must be one of {', '.join(PRESETS)}")
        out += PRESETS[preset]
    if ids:
        out += [s.strip().upper() for s in ids.split(",") if s.strip()]
    if not out:
        raise HTTPException(422, "pass ids=... or preset=...")
    if len(out) > 80:
        raise HTTPException(422, "at most 80 ids per request")
    return list(dict.fromkeys(out))


@router.get("/market/catalog")
def market_catalog() -> dict[str, Any]:
    gw = get_gateway()
    out = []
    for i in catalog().values():
        ch = gw.chain(i)
        venues = [v for v, prov in VENUES.items() if prov in i.symbols]
        out.append({"id": i.id, "name": i.name, "short": i.short, "group": i.group, "kind": i.kind, "exchange": i.exchange,
                    "exchange_name": sessions.EXCHANGES[i.exchange].name if i.exchange in sessions.EXCHANGES else i.exchange,
                    "currency": i.currency, "decimals": i.decimals, "feed": bool(ch),
                    "status": ch[0].data_status.value if ch else "awaiting_feed", "sources": [p.label for p in ch],
                    "providers": [p.name for p in ch], "venues": venues,
                    "timeframes": [tf for tf in TF_SECONDS if any(p.supports_tf(tf) for p in ch)]})
    return {"instruments": out, "overview": OVERVIEW, "ticker": TICKER_IDS, "timeframes": list(TF_SECONDS)}


@router.get("/market/snapshot")
async def snapshot(response: Response, ids: str | None = None, preset: str | None = None) -> dict[str, Any]:
    _cache(response, 5)
    return await get_gateway().snapshot(_ids(ids, preset))


@router.get("/market/bars")
async def bars(response: Response, id: str, tf: str = "15m", limit: int = Query(300, ge=10, le=1000),
               indicators: str = Query("", max_length=200)) -> dict[str, Any]:
    if tf not in TF_SECONDS:
        raise HTTPException(422, f"tf must be one of {', '.join(TF_SECONDS)}")
    try:
        out = await get_gateway().bars(id, tf, limit, [s for s in indicators.split(",") if s])
    except KeyError:
        raise HTTPException(404, f"Unknown instrument {id}") from None
    _cache(response, 10)
    return out


@router.get("/market/movers")
async def movers(response: Response, market: str = "nse", kind: str = "gainers", limit: int = Query(10, ge=1, le=50)) -> dict[str, Any]:
    if kind not in ("gainers", "losers", "active", "volume", "volatile"):
        raise HTTPException(422, "kind must be gainers, losers, active, volume or volatile")
    try:
        out = await get_gateway().movers(market, kind, limit)
    except KeyError:
        raise HTTPException(404, "market must be nse, bse or crypto") from None
    _cache(response, 15)
    return out


@router.get("/news")
async def news(response: Response, tags: str = "", limit: int = Query(30, ge=1, le=100)) -> dict[str, Any]:
    _cache(response, 120)
    return await get_gateway().news([t for t in tags.split(",") if t], limit)


@router.get("/calendar")
async def calendar(response: Response, countries: str = "", importance: str = "") -> dict[str, Any]:
    _cache(response, 300)
    return await get_gateway().calendar([c for c in countries.split(",") if c], [i for i in importance.split(",") if i])


@router.get("/market/sessions")
def market_sessions(response: Response) -> dict[str, Any]:
    _cache(response, 30)
    return {"server_time": time.time(), "exchanges": sessions.all_status()}


@router.get("/market/health")
def market_health() -> dict[str, Any]:
    gw = get_gateway()
    return gw.health() | {"stream": get_hub(gw).stats(), "server_time": time.time()}


@router.websocket("/market/stream")
async def stream(ws: WebSocket) -> None:
    """Protocol: client sends {"op":"subscribe","ids":[...]} / {"op":"unsubscribe","ids":[...]};
    server sends {"type":"hello"}, {"type":"snapshot","items":[...]}, {"type":"quotes","items":[...]},
    {"type":"bars","items":[{id, tf:"1m", t,o,h,l,c,v, provider, venue}]} (live 1-minute candles built from trades)
    and {"type":"ping"} (heartbeat every 20 s of silence)."""
    gw = get_gateway()
    hub = get_hub(gw)
    ip = ws.client.host if ws.client else None
    origin = ws.headers.get("origin")
    allowed = [o.strip() for o in os.environ.get("MARKET_STREAM_ALLOWED_ORIGINS", "").split(",") if o.strip()]
    if allowed and origin not in allowed:
        await ws.close(code=1008, reason="origin not allowed")
        return
    if len(hub.clients) >= MAX_CLIENTS or hub.clients_from(ip) >= MAX_PER_IP:
        await ws.close(code=1013, reason="too many connections; retry later")
        return
    await ws.accept()
    client = Client(ip)
    hub.add(client)
    await ws.send_json({"type": "hello", "server_time": time.time(), "max_ids": MAX_IDS})

    async def writer() -> None:
        while True:
            try:
                msg = await asyncio.wait_for(client.queue.get(), timeout=20)
            except TimeoutError:
                msg = {"type": "ping", "server_time": time.time(), "upstream": hub.ws_state}
            await ws.send_json(msg)

    wtask = asyncio.create_task(writer())
    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except ValueError:
                continue
            ids = [str(i).upper() for i in (msg.get("ids") or [])][:MAX_IDS]
            if msg.get("op") == "subscribe":
                client.ids |= set(ids)
                client.ids = set(list(client.ids)[:MAX_IDS])
                snap = await gw.snapshot(sorted(client.ids & set(ids)))
                client.offer({"type": "snapshot", "items": snap["items"]})
                recent = []
                for i in ids:
                    f = hub.primary_for(i) if "@" not in i else hub.feed(i.split("@", 1)[1].lower())
                    base = i.split("@", 1)[0]
                    if f is not None:
                        recent += [{"id": i, "tf": "1m", "provider": f.provider, "venue": f.label, **b.__dict__}
                                   for b in hub.candles.get(f"{base}@{f.provider.upper()}")[-3:]]
                if recent:
                    client.offer({"type": "bars", "items": recent})
            elif msg.get("op") == "unsubscribe":
                client.ids -= set(ids)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        wtask.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await wtask
        hub.remove(client)
