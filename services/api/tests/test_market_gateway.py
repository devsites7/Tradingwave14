"""Market-data gateway: providers, fallback, cache, freshness, sessions, stream fan-out and no-fabrication rules.
No test touches the network: every upstream is an ``httpx.MockTransport``."""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pytest
from fastapi.testclient import TestClient

from tw_api.modules.market_gateway import sessions
from tw_api.modules.market_gateway.cache import MemoryCache, RedisCache, make_cache
from tw_api.modules.market_gateway.http import ProviderClient
from tw_api.modules.market_gateway.indicators import compute
from tw_api.modules.market_gateway.models import Bar, NewsItem
from tw_api.modules.market_gateway.providers.base import resample
from tw_api.modules.market_gateway.providers.crypto import Coinbase, Kraken
from tw_api.modules.market_gateway.providers.fx import Frankfurter
from tw_api.modules.market_gateway.providers.keyed import EODHD, Finnhub, TwelveData
from tw_api.modules.market_gateway.providers.news import (
    CalendarSource,
    Feed,
    FinnhubNews,
    RssNews,
    dedupe,
    parse_rss,
)
from tw_api.modules.market_gateway.service import Gateway, set_gateway
from tw_api.modules.market_gateway.stream import Client, StreamHub, reset_hub

KEYS = ("EODHD_API_KEY", "TWELVEDATA_API_KEY", "FINNHUB_API_KEY", "FMP_API_KEY", "ANGELONE_API_KEY", "MARKET_PROVIDER_PERMISSIONS")
DOC = '{"eodhd": {"commercial_use": true, "public_display": true, "reference": "test licence"}, ' \
      '"twelvedata": {"commercial_use": true, "public_display": true, "reference": "test licence"}, ' \
      '"finnhub": {"commercial_use": true, "public_display": true, "reference": "test licence"}}'


@pytest.fixture(autouse=True)
def _no_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    for k in KEYS:
        monkeypatch.delenv(k, raising=False)


class Upstream:
    """Routes mock requests by URL substring; counts calls; can be told to fail."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.fail: set[str] = set()
        self.status_override: dict[str, int] = {}

    def __call__(self, req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        self.calls.append(url)
        for k, code in self.status_override.items():
            if k in url:
                return httpx.Response(code, headers={"retry-after": "120"} if code == 429 else {})
        if any(k in url for k in self.fail):
            return httpx.Response(503)
        if "coinbase.com/products/" in url and url.endswith("/stats"):
            prod = url.split("/products/")[1].split("/")[0]
            px = {"BTC-USD": ("50000", "48000"), "ETH-USD": ("2500", "2600")}.get(prod, ("10", "10"))
            return httpx.Response(200, json={"open": px[1], "high": "51000", "low": "47000", "last": px[0], "volume": "1234.5"})
        if "coinbase.com/products/" in url and "/candles" in url:
            gran = int(req.url.params["granularity"])
            end = 1_800_000_000 - 1_800_000_000 % gran
            rows = [[end - k * gran, 99.0, 101.0, 100.0, 100.5 + k % 3, 2.0] for k in range(300)]
            return httpx.Response(200, json=rows)
        if "kraken.com/0/public/Ticker" in url:
            return httpx.Response(200, json={"error": [], "result": {"XXBTZUSD": {"c": ["49999.5", "1"], "o": "49000", "h": ["1", "50500"],
                                                                                         "l": ["1", "48500"], "v": ["1", "900"]}}})
        if "frankfurter" in url:
            base = req.url.params["base"]
            sym = req.url.params["symbols"].split(",")
            return httpx.Response(200, json={"base": base, "rates": {"2026-12-09": {s: 1.1 for s in sym}, "2026-12-10": {s: 1.2 for s in sym}}})
        if "eodhd.com/api/real-time" in url:
            return httpx.Response(200, json=[{"code": "NSEI.INDX", "timestamp": 1_800_000_000, "close": 24000.5, "previousClose": 23900.0,
                                              "change": 100.5, "change_p": 0.42, "open": 23950, "high": 24050, "low": 23900, "volume": 0}])
        if "twelvedata.com/quote" in url:
            return httpx.Response(200, json={"symbol": "SPX", "close": "6000.25", "previous_close": "5990.00", "change": "10.25",
                                             "percent_change": "0.171", "timestamp": 1_800_000_000})
        if "finnhub.io/api/v1/quote" in url:
            return httpx.Response(200, json={"c": 0, "d": None, "dp": None, "h": 0, "l": 0, "o": 0, "pc": 0, "t": 0})
        if "rss" in url or "feeds" in url or ".xml" in url:
            return httpx.Response(200, text=RSS)
        return httpx.Response(404)


RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>T</title>
<item><title>Federal Reserve issues FOMC statement</title><link>https://example.gov/a</link><pubDate>Wed, 09 Dec 2026 19:00:00 GMT</pubDate>
<description>Full body that must not be republished</description></item>
<item><title>Federal Reserve issues FOMC statement </title><link>https://example.gov/a-dup</link><pubDate>Wed, 09 Dec 2026 18:00:00 GMT</pubDate></item>
<item><title>No date item</title><link>https://example.gov/b</link></item>
</channel></rss>"""


def make_gw(up: Upstream, clock: Any = None, providers: list[Any] | None = None) -> Gateway:
    t = httpx.MockTransport(up)
    clk = clock or (lambda: 1_796_990_000.0)
    mk = lambda n: ProviderClient(n, transport=t, clock=clk)
    provs = providers if providers is not None else [EODHD(mk("eodhd")), TwelveData(mk("twelvedata")), Finnhub(mk("finnhub")),
                                                     Coinbase(mk("coinbase")), Kraken(mk("kraken")), Frankfurter(mk("frankfurter"))]
    return Gateway(cache=MemoryCache(clock=clk), providers=provs, rss=RssNews(mk("rss")), finnhub_news=FinnhubNews(mk("fhn")),
                   calendar=CalendarSource(mk("cal")), clock=clk)


def run(coro: Any) -> Any:
    return asyncio.run(coro)


# ------------------------------------------------------------------ no fabrication
def test_unconfigured_instruments_are_awaiting_feed_with_no_numbers() -> None:
    up = Upstream()
    snap = run(make_gw(up).snapshot(["NIFTY50", "SENSEX", "MCXGOLD", "SPX", "FTSE", "N225"]))
    for it in snap["items"]:
        assert it["status"] == "awaiting_feed"
        for k in ("price", "change", "change_pct", "prev_close", "volume", "as_of"):
            assert it[k] is None, (it["id"], k)
        assert it["source"] is None
    assert up.calls == []   # nothing configured -> no upstream traffic at all


def test_live_crypto_values_come_verbatim_from_the_source() -> None:
    snap = run(make_gw(Upstream()).snapshot(["BTCUSD"]))
    it = snap["items"][0]
    assert it["status"] == "live" and it["source"] == "Coinbase Exchange" and it["source_url"]
    assert it["price"] == 50000.0 and it["prev_close"] == 48000.0
    assert it["change"] == pytest.approx(2000.0) and it["change_pct"] == pytest.approx(2000 / 48000 * 100)
    assert it["change_basis"] == "24h rolling" and it["market"]["state"] == "open"


def test_fx_is_labelled_daily_reference_ecb() -> None:
    it = run(make_gw(Upstream()).snapshot(["EURUSD"]))["items"][0]
    assert it["status"] == "daily_reference" and "ECB" in it["source"] and it["price"] == 1.2 and it["prev_close"] == 1.1
    assert "2026-12-10" in it["note"]


def test_fallback_provider_when_primary_fails() -> None:
    up = Upstream()
    up.fail.add("coinbase.com")
    it = run(make_gw(up).snapshot(["BTCUSD"]))["items"][0]
    assert it["source"] == "Kraken" and it["price"] == 49999.5 and it["status"] == "live"


def test_offline_without_cache_shows_no_number() -> None:
    up = Upstream()
    up.fail |= {"coinbase.com", "kraken.com"}
    it = run(make_gw(up).snapshot(["ETHUSD"]))["items"][0]
    assert it["status"] == "offline" and it["price"] is None and it["change"] is None


def test_last_good_value_is_served_then_marked_stale() -> None:
    now = [1_796_990_000.0]
    up = Upstream()
    gw = make_gw(up, clock=lambda: now[0])
    assert run(gw.snapshot(["BTCUSD"]))["items"][0]["status"] == "live"
    up.fail |= {"coinbase.com", "kraken.com"}
    now[0] += 30          # quote cache (10 s) expired, sources down
    it = run(gw.snapshot(["BTCUSD"]))["items"][0]
    assert it["price"] == 50000.0 and "last value" in it["note"]
    now[0] += 3600        # beyond the 120 s freshness budget of a live crypto feed
    for p in gw.providers:
        p.client.health.backoff_until = None
    it = run(gw.snapshot(["BTCUSD"]))["items"][0]
    assert it["status"] == "stale" and it["price"] == 50000.0


def test_finnhub_zero_quote_outside_plan_is_never_shown(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FINNHUB_API_KEY", "x")
    monkeypatch.setenv("MARKET_PROVIDER_PERMISSIONS", DOC)
    it = run(make_gw(Upstream()).snapshot(["NIFTY50"]))["items"][0]
    assert it["price"] is None and it["status"] == "offline"


def test_keyed_providers_parse_and_label(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EODHD_API_KEY", "k")
    monkeypatch.setenv("TWELVEDATA_API_KEY", "k")
    monkeypatch.setenv("MARKET_PROVIDER_PERMISSIONS", DOC)
    snap = run(make_gw(Upstream()).snapshot(["NIFTY50", "SPX"]))
    nifty, spx = snap["items"]
    assert nifty["source"] == "EODHD" and nifty["price"] == 24000.5 and nifty["change_pct"] == 0.42
    assert nifty["status"] in ("delayed", "stale", "market_closed")
    assert spx["price"] is None or spx["source"] in ("EODHD", "Twelve Data")


# ------------------------------------------------------------------ cache, single-flight, backoff
def test_concurrent_visitors_share_one_upstream_call() -> None:
    up = Upstream()
    gw = make_gw(up)

    async def many() -> None:
        await asyncio.gather(*(gw.snapshot(["BTCUSD", "ETHUSD"]) for _ in range(25)))

    run(many())
    stats = [c for c in up.calls if c.endswith("/stats")]
    assert len(stats) == 2, stats


def test_rate_limited_provider_backs_off() -> None:
    up = Upstream()
    up.status_override["coinbase.com"] = 429
    gw = make_gw(up)
    run(gw.snapshot(["BTCUSD"]))
    cb = next(p for p in gw.providers if p.name == "coinbase")
    assert cb.client.health.state == "backoff" and not cb.client.available()
    n = len([c for c in up.calls if "coinbase" in c])
    gw.cache = MemoryCache(clock=gw.clock)
    run(gw.snapshot(["BTCUSD"]))
    assert len([c for c in up.calls if "coinbase" in c]) == n   # not called again while backing off


def test_memory_cache_ttl() -> None:
    now = [0.0]
    c = MemoryCache(clock=lambda: now[0])
    c.set("a", {"x": 1}, 5)
    assert c.get("a") == {"x": 1}
    now[0] = 6
    assert c.get("a") is None


def test_redis_cache_falls_back_to_memory_when_unreachable() -> None:
    c = make_cache("redis://127.0.0.1:1/0")
    assert isinstance(c, RedisCache)
    c.set("k", [1, 2], 30)
    assert c.get("k") == [1, 2]


# ------------------------------------------------------------------ bars & indicators
def test_bars_resampled_and_indicators_computed() -> None:
    out = run(make_gw(Upstream()).bars("BTCUSD", "3m", 50, ["ema:20", "rsi:14", "macd:12:26:9", "bb:20:2", "vwap", "supertrend:10:3"]))
    assert out["status"] == "live" and len(out["bars"]) == 50
    ts = [b["t"] for b in out["bars"]]
    assert all(t % 180 == 0 for t in ts) and ts == sorted(ts)
    assert set(out["indicators"]) == {"ema:20", "rsi:14", "macd:12:26:9", "bb:20:2", "vwap", "supertrend:10:3"}
    assert len(out["indicators"]["ema:20"]["value"]) == 50


def test_daily_reference_rates_refuse_intraday_timeframes() -> None:
    out = run(make_gw(Upstream()).bars("EURUSD", "5m", 50))
    assert out["status"] == "awaiting_feed" and out["bars"] == [] and "not available" in out["note"]


def test_awaiting_feed_bars_are_empty() -> None:
    out = run(make_gw(Upstream()).bars("NIFTY50", "15m", 100, ["ema:20"]))
    assert out["status"] == "awaiting_feed" and out["bars"] == [] and out["indicators"] == {}


def test_resample_weekly_starts_monday() -> None:
    mon = int(datetime(2026, 12, 7, tzinfo=UTC).timestamp())
    bars = [Bar(mon + d * 86400, 1, 2 + d, 0.5, 1.5, 1) for d in range(10)]
    w = resample(bars, 604800)
    assert [b.t for b in w] == [mon, mon + 7 * 86400] and w[0].h == 8 and w[0].v == 7


def test_vwap_omitted_without_volume() -> None:
    bars = [Bar(i * 60, 1, 2, 0.5, 1.5, 0) for i in range(30)]
    assert "vwap" not in compute(bars, ["vwap"])


# ------------------------------------------------------------------ movers
def test_equity_movers_await_a_licensed_feed() -> None:
    out = run(make_gw(Upstream()).movers("nse", "gainers"))
    assert out["status"] == "awaiting_feed" and out["rows"] == [] and "NIFTY 50" in out["universe"]


def test_crypto_movers_rank_real_quotes() -> None:
    out = run(make_gw(Upstream()).movers("crypto", "gainers", 5))
    assert out["status"] == "live"
    assert [r["symbol"] for r in out["rows"]] == ["BTC/USD"]   # only BTC rose in the mock; zero movers excluded
    losers = run(make_gw(Upstream()).movers("crypto", "losers", 5))
    assert [r["symbol"] for r in losers["rows"]] == ["ETH/USD"]
    assert all(r["market_cap"] is None for r in out["rows"])


# ------------------------------------------------------------------ news & calendar
def test_rss_headlines_only_deduped_and_attributed() -> None:
    fd = Feed("t", "Test Publisher", "https://example.gov/rss.xml", "us", ("economy",), "public domain")
    items = parse_rss(RSS, fd)
    assert len(items) == 2   # undated item dropped
    d = dedupe(items)
    assert len(d) == 1 and d[0].source == "Test Publisher" and d[0].summary is None and d[0].image is None


def test_news_endpoint_shape() -> None:
    out = run(make_gw(Upstream()).news([], 10))
    assert out["status"] == "ok" and out["licensed_feed"] is False and out["note"]
    assert all(isinstance(NewsItem(**i), NewsItem) for i in out["items"])
    assert all(i["summary"] is None for i in out["items"])


def test_calendar_without_key_is_awaiting_feed() -> None:
    out = run(make_gw(Upstream()).calendar())
    assert out == out | {"status": "awaiting_feed", "events": []}


# ------------------------------------------------------------------ sessions
IST = ZoneInfo("Asia/Kolkata")


def at(y: int, m: int, d: int, hh: int, mm: int, tz: str) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=ZoneInfo(tz))


def test_nse_sessions_and_holidays() -> None:
    assert sessions.status("NSE", at(2026, 12, 11, 10, 0, "Asia/Kolkata"))["state"] == "open"
    assert sessions.status("NSE", at(2026, 12, 11, 9, 3, "Asia/Kolkata"))["state"] == "pre_open"
    assert sessions.status("NSE", at(2026, 12, 11, 16, 0, "Asia/Kolkata"))["state"] == "closed"
    xmas = sessions.status("NSE", at(2026, 12, 25, 11, 0, "Asia/Kolkata"))
    assert xmas["state"] == "holiday" and xmas["holiday"] == "Christmas" and xmas["holidays_verified"]
    assert sessions.status("NSE", at(2026, 12, 12, 11, 0, "Asia/Kolkata"))["state"] == "weekend"
    # 2027 list not yet published: reported as unverified rather than guessed
    assert sessions.status("NSE", at(2027, 1, 5, 11, 0, "Asia/Kolkata"))["holidays_verified"] is False


def test_nyse_holiday_early_close_and_lunch_breaks() -> None:
    assert sessions.status("NYSE", at(2026, 11, 26, 11, 0, "America/New_York"))["state"] == "holiday"
    assert sessions.status("NYSE", at(2026, 12, 24, 13, 30, "America/New_York"))["state"] == "closed"
    assert sessions.status("NYSE", at(2026, 12, 24, 12, 30, "America/New_York"))["state"] == "open"
    assert sessions.status("TSE", at(2026, 12, 11, 12, 0, "Asia/Tokyo"))["state"] == "break"
    assert sessions.status("HKEX", at(2026, 12, 11, 12, 30, "Asia/Hong_Kong"))["state"] == "break"
    assert sessions.status("LSE", at(2026, 12, 11, 12, 0, "Europe/London"))["holidays_verified"] is False


def test_mcx_evening_close_follows_us_dst() -> None:
    assert sessions.status("MCX", at(2026, 12, 11, 23, 45, "Asia/Kolkata"))["state"] == "open"     # US standard time
    assert sessions.status("MCX", at(2026, 7, 10, 23, 45, "Asia/Kolkata"))["state"] == "closed"    # US daylight time


def test_fx_24x5_and_crypto_24x7() -> None:
    assert sessions.status("FX", at(2026, 12, 12, 12, 0, "America/New_York"))["state"] == "weekend"
    assert sessions.status("FX", at(2026, 12, 13, 17, 30, "America/New_York"))["state"] == "open"
    assert sessions.status("CRYPTO", at(2026, 12, 12, 3, 0, "UTC"))["state"] == "open"


# ------------------------------------------------------------------ stream fan-out
def test_stream_hub_fans_out_one_poll_to_many_clients() -> None:
    up = Upstream()
    gw = make_gw(up)
    hub = StreamHub(gw, upstream_ws=False)
    clients = [Client() for _ in range(40)]
    for c in clients:
        c.ids = {"BTCUSD", "EURUSD"}
        hub.clients.add(c)
    run(hub.poll_once())
    hub.flush()
    assert all(c.queue.qsize() == 1 for c in clients)
    assert len([u for u in up.calls if u.endswith("/stats")]) == 1
    # unchanged values are not re-sent
    run(hub.poll_once())
    hub.flush()
    assert all(c.queue.qsize() == 1 for c in clients)


def test_stream_ticker_message_updates_cache_and_publishes() -> None:
    gw = make_gw(Upstream())
    hub = StreamHub(gw, upstream_ws=False)
    c = Client()
    c.ids = {"BTCUSD"}
    hub.clients.add(c)
    hub.on_ticker({"type": "ticker", "product_id": "BTC-USD", "price": "51000.5", "open_24h": "50000", "volume_24h": "10"})
    hub.flush()
    msg = c.queue.get_nowait()
    assert msg["items"][0]["price"] == 51000.5 and msg["items"][0]["status"] == "live"
    assert gw.cache.get("q:BTCUSD")["price"] == 51000.5


def test_slow_client_drops_oldest_not_blocks() -> None:
    c = Client()
    for i in range(250):
        c.offer({"n": i})
    assert c.queue.qsize() == 200 and c.dropped == 50


# ------------------------------------------------------------------ HTTP + WebSocket routes
@pytest.fixture
def mgw(client: TestClient) -> Any:
    gw = make_gw(Upstream())
    set_gateway(gw)
    reset_hub()
    yield gw
    set_gateway(None)
    reset_hub()


def test_routes(client: TestClient, mgw: Gateway) -> None:
    r = client.get("/api/v1/market/snapshot", params={"preset": "ticker"})
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 21
    for it in items:
        assert (it["price"] is None) == (it["status"] in ("awaiting_feed", "offline"))
    assert client.get("/api/v1/market/sessions").json()["exchanges"]
    assert client.get("/api/v1/market/bars", params={"id": "BTCUSD", "tf": "1h", "indicators": "ema:9"}).json()["status"] == "live"
    assert client.get("/api/v1/market/bars", params={"id": "NOPE"}).status_code == 404
    assert client.get("/api/v1/market/bars", params={"id": "BTCUSD", "tf": "2m"}).status_code == 422
    assert client.get("/api/v1/market/movers", params={"market": "bse"}).json()["status"] == "awaiting_feed"
    assert client.get("/api/v1/news").json()["status"] == "ok"
    assert client.get("/api/v1/calendar").json()["status"] == "awaiting_feed"
    h = client.get("/api/v1/market/health").json()
    assert {p["name"] for p in h["providers"]} >= {"coinbase", "frankfurter"} and h["cache"] == "memory"
    cat = client.get("/api/v1/market/catalog").json()
    assert next(i for i in cat["instruments"] if i["id"] == "NIFTY50")["feed"] is False


def test_websocket_stream(client: TestClient, mgw: Gateway, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MARKET_STREAM_UPSTREAM_WS", "0")
    with client.websocket_connect("/api/v1/market/stream") as ws:
        assert ws.receive_json()["type"] == "hello"
        ws.send_text(json.dumps({"op": "subscribe", "ids": ["BTCUSD", "NIFTY50"]}))
        snap = ws.receive_json()
        assert snap["type"] == "snapshot"
        by = {i["id"]: i for i in snap["items"]}
        assert by["BTCUSD"]["status"] == "live" and by["NIFTY50"]["status"] == "awaiting_feed" and by["NIFTY50"]["price"] is None
