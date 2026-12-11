"""Version 14 market-data integration: live crypto streams (Coinbase + Kraken), candle construction, failover between
equivalent instruments, heartbeat / reconnect, stale detection, status labels, public-display permission enforcement,
rate limits, concurrent visitors and the Market Data Administration API.

No test touches the network: upstream sockets are scripted fakes and REST upstreams are ``httpx.MockTransport``.
A live smoke test against the real exchanges is in ``scripts/market_smoke.py`` (run manually / after deploy).
"""

from __future__ import annotations

import asyncio
import json
from collections import deque
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from tw_api.modules.market_gateway.cache import MemoryCache
from tw_api.modules.market_gateway.http import ProviderClient
from tw_api.modules.market_gateway.models import Bar, Status
from tw_api.modules.market_gateway.policy import Policy, PolicyError, permission
from tw_api.modules.market_gateway.providers.base import resample
from tw_api.modules.market_gateway.providers.crypto import Coinbase, Kraken
from tw_api.modules.market_gateway.providers.fx import Frankfurter
from tw_api.modules.market_gateway.providers.keyed import EODHD, AngelOne, TrueData
from tw_api.modules.market_gateway.service import Gateway, set_gateway
from tw_api.modules.market_gateway.stream import CandleBuilder, Client, CoinbaseFeed, KrakenFeed, StreamHub, reset_hub

from .billing_helpers import make_admin
from .test_market_gateway import Upstream, make_gw, run

NOW = 1_796_990_000.0


@pytest.fixture(autouse=True)
def _clean(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in ("EODHD_API_KEY", "TWELVEDATA_API_KEY", "FINNHUB_API_KEY", "MARKET_PROVIDER_PERMISSIONS", "ANGELONE_API_KEY",
              "ANGELONE_CLIENT_CODE", "ANGELONE_PIN", "ANGELONE_TOTP_SECRET", "ANGELONE_MD_PUBLIC_DISPLAY_PERMITTED",
              "TRUEDATA_API_USER", "TRUEDATA_API_PASSWORD"):
        monkeypatch.delenv(k, raising=False)


# ------------------------------------------------------------------ scripted WebSocket
class FakeWS:
    def __init__(self, script: list[Any], hang: bool = False) -> None:
        self.script = deque(script)
        self.sent: list[dict[str, Any]] = []
        self.hang = hang

    async def __aenter__(self) -> FakeWS:
        return self

    async def __aexit__(self, *a: Any) -> None:
        return None

    async def send(self, m: str) -> None:
        self.sent.append(json.loads(m))

    async def recv(self) -> str:
        if self.script:
            item = self.script.popleft()
            if isinstance(item, Exception):
                raise item
            return json.dumps(item) if not isinstance(item, str) else item
        if self.hang:
            await asyncio.sleep(3600)
        raise ConnectionError("closed by server")


class Connector:
    """Each connect() pops the next scripted session; an Exception entry fails the handshake."""

    def __init__(self, sessions: list[Any]) -> None:
        self.sessions = deque(sessions)
        self.urls: list[str] = []
        self.opened: list[FakeWS] = []

    def __call__(self, url: str) -> Any:
        self.urls.append(url)
        s = self.sessions.popleft() if self.sessions else ConnectionRefusedError("no more sessions")
        if isinstance(s, Exception):
            raise s
        self.opened.append(s)
        return s


def cb_tick(price: str, size: str = "0.5", product: str = "BTC-USD", ts: str = "2026-12-11T10:00:05.000000Z") -> dict[str, Any]:
    return {"type": "ticker", "product_id": product, "price": price, "open_24h": "48000", "high_24h": "51000", "low_24h": "47000",
            "volume_24h": "1000", "last_size": size, "time": ts}


def kr_ticker(last: float, sym: str = "BTC/USD") -> dict[str, Any]:
    return {"channel": "ticker", "type": "update", "data": [{"symbol": sym, "last": last, "change": -500.0, "high": 50500.0,
                                                             "low": 48000.0, "volume": 900.0}]}


def kr_trade(price: float, qty: float, ts: str = "2026-12-11T10:00:07.000000Z") -> dict[str, Any]:
    return {"channel": "trade", "type": "update", "data": [{"symbol": "BTC/USD", "price": price, "qty": qty, "timestamp": ts}]}


def hub_for(gw: Gateway, connector: Any = None, clock: Any = None, hb: float = 30.0) -> StreamHub:
    return StreamHub(gw, upstream_ws=False, connector=connector, heartbeat_timeout=hb, clock=clock or (lambda: NOW))


async def no_sleep(_: float) -> None:
    await asyncio.sleep(0)


def sub(hub: StreamHub, *ids: str) -> Client:
    c = Client("1.2.3.4")
    c.ids |= set(ids)
    hub.clients.add(c)
    return c


def drain(c: Client) -> list[dict[str, Any]]:
    out = []
    while not c.queue.empty():
        out.append(c.queue.get_nowait())
    return out


# ------------------------------------------------------------------ 1. Coinbase live stream
def test_coinbase_stream_subscribes_with_heartbeat_and_publishes_live_quotes() -> None:
    gw = make_gw(Upstream())
    ws = FakeWS([{"type": "subscriptions"}, {"type": "heartbeat", "product_id": "BTC-USD"}, cb_tick("50000"), cb_tick("50100", "0.25")])
    conn = Connector([ws])
    hub = hub_for(gw, conn)
    c = sub(hub, "BTCUSD", "BTCUSD@COINBASE")
    feed = hub.feed("coinbase")
    run(hub.run_feed(feed, max_attempts=1, sleep=no_sleep))
    assert conn.urls == ["wss://ws-feed.exchange.coinbase.com"]
    assert ws.sent[0]["channels"] == ["ticker", "heartbeat"] and "BTC-USD" in ws.sent[0]["product_ids"]
    assert feed.stats.last_heartbeat is not None and feed.stats.messages == 4
    hub.flush()
    msgs = drain(c)
    quotes = {i["id"]: i for m in msgs if m["type"] == "quotes" for i in m["items"]}
    for qid in ("BTCUSD", "BTCUSD@COINBASE"):
        q = quotes[qid]
        assert q["price"] == 50100.0 and q["status"] == "live" and q["provider"] == "coinbase"
        assert q["exchange_name"] == "Coinbase Exchange" and q["instrument_id"] == qid and q["last_update"]
        assert q["change"] == 2100.0


# ------------------------------------------------------------------ 2. Kraken live stream
def test_kraken_v2_stream_parses_ticker_and_trades() -> None:
    gw = make_gw(Upstream())
    ws = FakeWS([{"method": "subscribe", "success": True}, {"channel": "heartbeat"}, kr_ticker(49500.0), kr_trade(49510.0, 0.2)])
    hub = hub_for(gw, Connector([ws]))
    c = sub(hub, "BTCUSD@KRAKEN")
    kr = hub.feed("kraken")
    run(hub.run_feed(kr, max_attempts=1, sleep=no_sleep))
    chans = {m["params"]["channel"] for m in ws.sent}
    assert chans == {"ticker", "trade"} and "BTC/USD" in ws.sent[0]["params"]["symbol"]
    assert kr.stats.last_heartbeat is not None
    hub.flush()
    msgs = drain(c)
    q = [i for m in msgs if m["type"] == "quotes" for i in m["items"]][-1]
    assert q["id"] == "BTCUSD@KRAKEN" and q["provider"] == "kraken" and q["exchange_name"] == "Kraken"
    assert q["price"] == 49510.0 and q["prev_close"] == 50000.0     # 24h open = last - change
    bars = [i for m in msgs if m["type"] == "bars" for i in m["items"]]
    assert bars and bars[-1]["c"] == 49510.0 and bars[-1]["v"] == 0.2 and bars[-1]["provider"] == "kraken"


# ------------------------------------------------------------------ 3. failover only between equivalent instruments
def test_failover_switches_canonical_id_to_kraken_and_labels_it() -> None:
    gw = make_gw(Upstream())
    now = [NOW]
    hub = hub_for(gw, clock=lambda: now[0])
    c = sub(hub, "BTCUSD", "ETHUSD")
    cb, kr = hub.feed("coinbase"), hub.feed("kraken")
    for f in (cb, kr):
        f.stats.state, f.stats.last_message = "connected", now[0]
    for t in cb.parse(cb_tick("50000"), now[0]):
        hub.on_tick(cb, t)
    for t in kr.parse(kr_ticker(49990.0), now[0]):
        hub.on_tick(kr, t)
    hub.flush()
    first = [i for m in drain(c) if m["type"] == "quotes" for i in m["items"] if i["id"] == "BTCUSD"]
    assert [q["provider"] for q in first] == ["coinbase"]          # Kraken does not overwrite while Coinbase is healthy
    cb.stats.state = "reconnecting"                                 # Coinbase drops
    for t in kr.parse(kr_ticker(49980.0), now[0]):
        hub.on_tick(kr, t)
    hub.flush()
    after = [i for m in drain(c) if m["type"] == "quotes" for i in m["items"] if i["id"] == "BTCUSD"]
    assert after[-1]["provider"] == "kraken" and after[-1]["exchange_name"] == "Kraken" and after[-1]["price"] == 49980.0
    assert hub.stats()["primary"]["BTCUSD"] == "kraken"
    # change is computed against Kraken's own 24h reference, never Coinbase's
    assert after[-1]["prev_close"] == 49980.0 + 500.0


def test_venue_ids_never_mix_exchanges() -> None:
    gw = make_gw(Upstream())
    hub = hub_for(gw)
    c = sub(hub, "BTCUSD@COINBASE")
    cb, kr = hub.feed("coinbase"), hub.feed("kraken")
    for f in (cb, kr):
        f.stats.state, f.stats.last_message = "connected", NOW
    for t in kr.parse(kr_ticker(1.0), NOW):
        hub.on_tick(kr, t)
    hub.flush()
    assert drain(c) == []    # a Kraken print never reaches a Coinbase-pinned subscriber


def test_rest_fallback_and_venue_pinned_bars_name_their_exchange() -> None:
    up = Upstream()
    up.fail.add("coinbase.com")
    gw = make_gw(up)
    it = run(gw.snapshot(["BTCUSD"]))["items"][0]
    assert it["source"] == "Kraken" and it["exchange_name"] == "Kraken" and it["provider"] == "kraken"
    pinned = run(gw.snapshot(["BTCUSD@COINBASE"]))["items"][0]
    assert pinned["price"] is None and pinned["status"] == "offline"     # no silent substitution for a pinned venue


# ------------------------------------------------------------------ 4. reconnect + heartbeat watchdog
def test_reconnects_with_backoff_after_handshake_failure_and_drop() -> None:
    gw = make_gw(Upstream())
    conn = Connector([ConnectionRefusedError("down"), FakeWS([cb_tick("50000")]), FakeWS([cb_tick("50001")])])
    hub = hub_for(gw, conn)
    delays: list[float] = []

    async def rec(d: float) -> None:
        delays.append(d)

    feed = hub.feed("coinbase")
    run(hub.run_feed(feed, max_attempts=3, sleep=rec))
    assert len(conn.urls) == 3 and feed.stats.reconnects == 3 and feed.stats.errors >= 3
    assert delays[0] < delays[1] or delays[1] < 2.0 * 1.2 + 1e-9    # jittered exponential backoff, reset after success
    assert all(0 < d <= 60 * 1.2 for d in delays)


def test_silent_socket_is_detected_by_heartbeat_watchdog() -> None:
    gw = make_gw(Upstream())
    conn = Connector([FakeWS([cb_tick("50000")], hang=True)])
    hub = hub_for(gw, conn, hb=0.05)
    feed = hub.feed("coinbase")
    run(hub.run_feed(feed, max_attempts=1, sleep=no_sleep))
    assert feed.stats.heartbeat_timeouts == 1 and feed.stats.state == "reconnecting"
    assert "heartbeat" in (feed.stats.last_error or "")


# ------------------------------------------------------------------ 5/6. historical candles + candle accuracy
def test_all_requested_timeframes_load_for_crypto() -> None:
    gw = make_gw(Upstream())
    for tf in ("1m", "3m", "5m", "15m", "30m", "1h", "4h", "1d"):
        out = run(gw.bars("BTCUSD", tf, 50))
        assert out["status"] == "live" and len(out["bars"]) == 50 and out["provider"] == "coinbase", tf
        ts = [b["t"] for b in out["bars"]]
        sec = {"1m": 60, "3m": 180, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400}[tf]
        assert all(t % sec == 0 for t in ts) and ts == sorted(ts)


def test_4h_candles_are_exact_aggregates_of_1h() -> None:
    hourly = [Bar(14400 * 10 + 3600 * k, 100 + k, 110 + k, 90 - k, 101 + k, 1.0 + k) for k in range(8)]
    four = resample(hourly, 14400)
    assert len(four) == 2
    a = four[0]
    assert (a.o, a.h, a.l, a.c, a.v) == (100, 113, 87, 104, 1 + 2 + 3 + 4)


def test_candle_builder_ohlcv_from_trades() -> None:
    cb = CandleBuilder()
    t0 = 1_800_000_000 - 1_800_000_000 % 60
    for price, size, dt in [(100.0, 1.0, 1), (105.0, 0.5, 10), (99.0, 2.0, 30), (101.0, 1.5, 59), (102.0, 1.0, 61)]:
        cb.add("X", price, size, t0 + dt)
    assert cb.add("X", 1.0, 1.0, t0 - 5) is None            # late trade for a closed minute is ignored
    a, b = cb.get("X")
    assert (a.t, a.o, a.h, a.l, a.c, a.v) == (t0, 100.0, 105.0, 99.0, 101.0, 5.0)
    assert (b.t, b.o, b.c, b.v) == (t0 + 60, 102.0, 102.0, 1.0)


def test_kraken_4h_uses_native_240_minute_interval() -> None:
    seen: list[str] = []

    def h(req: httpx.Request) -> httpx.Response:
        seen.append(str(req.url))
        rows = [[14400 * k, "1", "2", "0.5", "1.5", "1.2", "10", 5] for k in range(10)]
        return httpx.Response(200, json={"error": [], "result": {"XXBTZUSD": rows, "last": 0}})

    k = Kraken(ProviderClient("kraken", transport=httpx.MockTransport(h)))
    gw = Gateway(cache=MemoryCache(), providers=[k], clock=lambda: NOW)
    out = run(gw.bars("BTCUSD", "4h", 5))
    assert "interval=240" in seen[0] and len(out["bars"]) == 5 and out["source"] == "Kraken"


# ------------------------------------------------------------------ 7. stale-feed detection + status labels
def test_status_labels_daily_reference_market_closed_stale() -> None:
    gw = make_gw(Upstream())
    fx = run(gw.snapshot(["EURUSD", "USDINR", "GBPUSD", "USDJPY", "AUDUSD"]))["items"]
    assert {i["status"] for i in fx} <= {"daily_reference", "stale"} and all(i["price"] is not None for i in fx)
    assert all(i["status"] != "live" for i in fx)                   # reference rates are never labelled live
    from tw_api.modules.market_gateway.models import Quote

    q = Quote(id="X", price=1.0, as_of=NOW - 10, status=Status.DELAYED)
    ins = gw.cat["SPX"]
    assert gw._label(ins, q, None, {"state": "closed", "mode": "regular"}).status == Status.MARKET_CLOSED
    q2 = Quote(id="X", price=1.0, as_of=NOW - 7200, status=Status.LIVE)
    assert gw._label(ins, q2, gw.providers[3], {"state": "open", "mode": "regular"}).status == Status.STALE
    q3 = Quote(id="X", price=1.0, as_of=NOW - 7200, status=Status.LIVE)
    assert gw._label(gw.cat["BTCUSD"], q3, gw.providers[3], {"state": "open", "mode": "24x7"}).status == Status.STALE


def test_every_price_carries_provider_exchange_timestamp_status_and_id() -> None:
    gw = make_gw(Upstream())
    for it in run(gw.snapshot(["BTCUSD", "EURUSD", "NIFTY50"]))["items"]:
        for k in ("provider", "exchange_name", "last_update", "status", "instrument_id"):
            assert k in it, k
        if it["price"] is not None:
            assert it["provider"] and it["exchange_name"] and it["last_update"] and it["source"]


# ------------------------------------------------------------------ 8. missing data
def test_indian_markets_return_null_and_awaiting_feed() -> None:
    gw = make_gw(Upstream())
    ids = ["NIFTY50", "BANKNIFTY", "NIFTYFIN", "SENSEX", "NIFTYIT", "NIFTYMIDCAP", "NSE:RELIANCE", "BSE:TCS", "NFO:NIFTY-FUT",
           "NFO:BANKNIFTY-OPT", "MCXGOLD", "MCXSILVER", "MCXCRUDE", "MCXNATURALGAS", "NASDAQ:AAPL", "XETRA:SAP", "TSE:7203", "XAUUSD"]
    items = run(gw.snapshot(ids))["items"]
    assert len(items) == len(ids)
    for it in items:
        assert it["status"] == "awaiting_feed" and it["price"] is None and it["change_pct"] is None, it["id"]
    b = run(gw.bars("NIFTY50", "15m", 50))
    assert b["status"] == "awaiting_feed" and b["bars"] == []


def test_fx_intraday_timeframe_is_refused_not_invented() -> None:
    b = run(make_gw(Upstream()).bars("EURUSD", "1h", 50))
    assert b["bars"] == [] and b["status"] == "awaiting_feed" and "timeframe" in b["note"]


# ------------------------------------------------------------------ 9. rate limits
def test_rate_limit_is_recorded_and_respected() -> None:
    up = Upstream()
    up.status_override["coinbase.com"] = 429
    gw = make_gw(up)
    run(gw.snapshot(["BTCUSD"]))
    cb = next(p for p in gw.providers if p.name == "coinbase")
    row = next(r for r in gw.provider_rows() if r["name"] == "coinbase")
    assert row["rate_limited"] and row["rate_limit_hits"] >= 1 and not cb.client.available()
    calls = len(up.calls)
    gw.cache = MemoryCache(clock=lambda: NOW)
    gw.policy.cache = gw.cache
    run(gw.snapshot(["BTCUSD@COINBASE"]))
    assert not any("coinbase.com" in u for u in up.calls[calls:])   # no calls while the 429 back-off runs


# ------------------------------------------------------------------ 10. many concurrent visitors, one upstream
def test_many_visitors_share_one_upstream_and_bounded_queues() -> None:
    gw = make_gw(Upstream())
    ws = FakeWS([cb_tick(str(50000 + i)) for i in range(400)])
    conn = Connector([ws])
    hub = hub_for(gw, conn)
    clients = [sub(hub, "BTCUSD") for _ in range(250)]
    feed = hub.feed("coinbase")

    async def go() -> None:
        orig = feed.parse

        def parse(msg: Any, received: float) -> Any:
            out = orig(msg, received)
            hub.flush()      # flush after every tick: worst case for queue growth
            return out

        feed.parse = parse  # type: ignore[method-assign]
        await hub.run_feed(feed, max_attempts=1, sleep=no_sleep)

    run(go())
    assert len(conn.urls) == 1                                   # one upstream socket for 250 visitors
    assert all(c.queue.qsize() <= 200 for c in clients)          # bounded
    assert all(c.dropped > 0 for c in clients)                    # slow consumers lose oldest messages, hub never blocks


# ------------------------------------------------------------------ 11. public-display permission enforcement
def test_keyed_provider_with_key_but_no_documented_permission_stays_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EODHD_API_KEY", "k")
    up = Upstream()
    it = run(make_gw(up).snapshot(["NIFTY50"]))["items"][0]
    assert it["status"] == "awaiting_feed" and it["price"] is None and not any("eodhd" in u for u in up.calls)
    monkeypatch.setenv("MARKET_PROVIDER_PERMISSIONS", json.dumps({"eodhd": {"commercial_use": True, "public_display": False,
                                                                           "reference": "personal plan"}}))
    assert not permission("eodhd").satisfied                     # both rights + a reference are required
    monkeypatch.setenv("MARKET_PROVIDER_PERMISSIONS", json.dumps({"eodhd": {"commercial_use": True, "public_display": True,
                                                                           "reference": "Licence #42"}}))
    it = run(make_gw(Upstream()).snapshot(["NIFTY50"]))["items"][0]
    assert it["source"] == "EODHD" and it["price"] == 24000.5


def test_angel_one_is_private_only_even_with_credentials_and_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in ("ANGELONE_API_KEY", "ANGELONE_CLIENT_CODE", "ANGELONE_PIN", "ANGELONE_TOTP_SECRET"):
        monkeypatch.setenv(k, "x")
    monkeypatch.setenv("ANGELONE_MD_PUBLIC_DISPLAY_PERMITTED", "true")
    monkeypatch.setenv("MARKET_PROVIDER_PERMISSIONS", json.dumps({"angelone": {"commercial_use": True, "public_display": True,
                                                                              "reference": "x"}}))
    a = AngelOne(ProviderClient("angelone"))
    gw = Gateway(cache=MemoryCache(), providers=[a], clock=lambda: NOW)
    assert a.configured() and gw.chain(gw.cat["NIFTY50"]) == []
    assert permission("angelone").basis == "private_only"
    with pytest.raises(PolicyError):
        gw.policy.set_enabled("angelone", True)


def test_truedata_needs_written_permission(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRUEDATA_API_USER", "u")
    monkeypatch.setenv("TRUEDATA_API_PASSWORD", "p")
    gw = Gateway(cache=MemoryCache(), providers=[TrueData(ProviderClient("truedata"))], clock=lambda: NOW)
    assert gw.chain(gw.cat["NIFTY50"]) == []
    with pytest.raises(PolicyError):
        gw.policy.set_enabled("truedata", True)


def test_admin_disable_takes_provider_off_public_streams_and_snapshots() -> None:
    gw = make_gw(Upstream())
    gw.policy.set_enabled("coinbase", False)
    it = run(gw.snapshot(["BTCUSD"]))["items"][0]
    assert it["provider"] == "kraken"
    hub = hub_for(gw)
    c = sub(hub, "BTCUSD@COINBASE")
    cb = hub.feed("coinbase")
    cb.stats.state, cb.stats.last_message = "connected", NOW
    for t in cb.parse(cb_tick("1"), NOW):
        hub.on_tick(cb, t)
    hub.flush()
    assert drain(c) == []
    gw.policy.set_enabled("coinbase", True)
    assert gw.policy.public_ok("coinbase")


def test_policy_load_never_reenables_unpermitted() -> None:
    p = Policy(MemoryCache())
    p.load({"eodhd": True, "kraken": False})
    assert not p.public_ok("eodhd") and not p.enabled("kraken")


# ------------------------------------------------------------------ HTTP: catalog, ws limits, admin
@pytest.fixture
def v14(client: TestClient) -> Any:
    gw = make_gw(Upstream())
    set_gateway(gw)
    reset_hub()
    yield gw
    set_gateway(None)
    reset_hub()


def test_catalog_lists_timeframes_venues_and_awaiting_feeds(client: TestClient, v14: Gateway) -> None:
    cat = client.get("/api/v1/market/catalog").json()
    assert cat["timeframes"] == ["1m", "3m", "5m", "15m", "30m", "1h", "4h", "1d", "1w"]
    btc = next(i for i in cat["instruments"] if i["id"] == "BTCUSD")
    assert btc["venues"] == ["COINBASE", "KRAKEN"] and "4h" in btc["timeframes"]
    nifty = next(i for i in cat["instruments"] if i["id"] == "NIFTY50")
    assert nifty["status"] == "awaiting_feed" and nifty["timeframes"] == []
    eur = next(i for i in cat["instruments"] if i["id"] == "EURUSD")
    assert eur["status"] == "daily_reference" and eur["timeframes"] == ["1d", "1w"]
    assert client.get("/api/v1/market/bars", params={"id": "BTCUSD", "tf": "4h"}).json()["status"] == "live"


def test_admin_market_providers_api(client: TestClient, v14: Gateway) -> None:
    admin = make_admin(client, "MarketAdmin")
    r = admin.get("/admin/market/providers")
    assert r.status_code == 200
    rows = {p["name"]: p for p in r.json()["providers"]}
    assert rows["coinbase"]["permission"]["basis"] == "not_required" and rows["coinbase"]["public"]
    assert rows["eodhd"]["permission"]["basis"] == "not_documented" and not rows["eodhd"]["can_enable"]
    for k in ("state", "auth", "coverage", "last_success", "latency_ms_avg", "errors_total", "rate_limited", "enabled"):
        assert k in rows["kraken"]
    assert "stream" in rows["coinbase"] and "reconnects" in rows["coinbase"]["stream"]
    bad = admin.put("/admin/market/providers/eodhd", json={"enabled": True, "reason": "try to activate paid feed"})
    assert bad.status_code == 409
    ok = admin.put("/admin/market/providers/kraken", json={"enabled": False, "reason": "maintenance window"})
    assert ok.status_code == 200
    assert next(p for p in ok.json()["providers"] if p["name"] == "kraken")["enabled"] is False
    assert admin.put("/admin/market/providers/kraken", json={"enabled": True, "reason": "maintenance over"}).status_code == 200
    audit = admin.get("/admin/audit", params={"action": "admin.market_provider_refused", "limit": 1}).json()["items"]
    assert audit and audit[0]["entity_id"] == "eodhd"


def test_admin_market_api_refuses_non_admins(client: TestClient, user: Any, v14: Gateway) -> None:
    assert user.get("/admin/market/providers").status_code == 403
