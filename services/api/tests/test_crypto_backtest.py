"""Crypto backtests on real exchange candles: Coinbase paging, Kraken's 720-candle window, caching, labelling.

No network: both exchanges are ``httpx.MockTransport`` fakes. The candle values they return are arithmetic test
fixtures (a deterministic saw-tooth), not market data; the live check against the real exchanges is a separate,
manual run (see docs/12-crypto-backtests-real-data.md).
"""

from __future__ import annotations

import copy
import time
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest

from .conftest import EMA_DSL, signup
from tw_api.modules.backtest import crypto_data
from tw_api.modules.backtest.crypto_data import CryptoBarLoader, CryptoDataError
from tw_api.modules.market_gateway.http import ProviderClient
from wave_core.instruments import get_instrument

CRYPTO_DSL: dict[str, Any] = copy.deepcopy(EMA_DSL) | {"timeframe": "1h", "instruments": ["COINBASE:BTCUSD"],
                                                     "sizing": {"mode": "pct_capital", "value": 50}}
CRYPTO_DSL.pop("session")


def _px(t: int) -> tuple[float, float, float, float]:
    base = 100.0 + (t // 3600) % 48 - abs((t // 3600) % 48 - 24) * 0.5  # fixture saw-tooth, not a price
    return base, base + 1.0, base - 1.0, base + 0.25


def _iso_ts(s: str) -> int:
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp())


class FakeCoinbase:
    def __init__(self, drop: set[int] | None = None, status: int = 200, retry_after: str | None = None) -> None:
        self.calls: list[dict[str, str]] = []
        self.drop = drop or set()
        self.status = status
        self.retry_after = retry_after

    def __call__(self, req: httpx.Request) -> httpx.Response:
        p = dict(req.url.params)
        self.calls.append(p)
        if self.status != 200:
            return httpx.Response(self.status, headers={"retry-after": self.retry_after or "60"}, json={"message": "slow down"})
        g = int(p["granularity"])
        a, b = _iso_ts(p["start"]), _iso_ts(p["end"])
        assert (b - a) // g + 1 <= 300, "Coinbase allows at most 300 candles per request"
        now = int(time.time())
        rows = []
        for t in range(a, b + 1, g):
            if t in self.drop or t + g > now:
                continue
            o, h, lo, c = _px(t)
            rows.append([t, lo, h, o, c, 2.5])  # [time, low, high, open, close, volume]
        return httpx.Response(200, json=rows[::-1])  # newest first, like the real API


class FakeKraken:
    def __init__(self) -> None:
        self.calls: list[dict[str, str]] = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        p = dict(req.url.params)
        self.calls.append(p)
        g = int(p["interval"]) * 60
        now = int(time.time())
        last = now - now % g  # the still-forming candle, as Kraken returns it
        rows = []
        for k in range(720):
            t = last - (719 - k) * g
            o, h, lo, c = _px(t)
            rows.append([t, f"{o:.1f}", f"{h:.1f}", f"{lo:.1f}", f"{c:.1f}", f"{o:.1f}", "3.0", 10])
        return httpx.Response(200, json={"error": [], "result": {"XXBTZUSD": rows, "last": last}})


@pytest.fixture
def fakes():
    cb, kr = FakeCoinbase(), FakeKraken()
    loader = CryptoBarLoader(
        coinbase=ProviderClient("coinbase", transport=httpx.MockTransport(cb)),
        kraken=ProviderClient("kraken", transport=httpx.MockTransport(kr)),
    )
    crypto_data.set_loader(loader)
    yield cb, kr, loader
    crypto_data.set_loader(None)


def _today() -> date:
    return datetime.now(UTC).date()


def _strategy(u, symbol: str = "COINBASE:BTCUSD", **over: Any) -> str:
    dsl = CRYPTO_DSL | {"instruments": [symbol]} | over
    r = u.post("/strategies", json={"name": f"crypto {symbol}", "dsl": dsl})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_coinbase_backtest_pages_and_labels(client, fakes):
    cb, _, _ = fakes
    u = signup(client, "Cb")
    sid = _strategy(u)
    end = _today() - timedelta(days=1)
    start = end - timedelta(days=29)  # 30 UTC days x 24 = 720 hourly candles -> 3 pages (300 + 300 + 120)
    r = u.post("/backtests", json={"strategy_id": sid, "start": start.isoformat(), "end": end.isoformat(), "capital": 10000})
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "completed", r.json()
    assert len(cb.calls) == 3 and {c["granularity"] for c in cb.calls} == {"3600"}
    full = u.get(f"/backtests/{r.json()['id']}").json()
    assert full["data_source"] == "coinbase" and full["synthetic"] is False and full["currency"] == "USD"
    assert full["charges_model"] == "crypto_spot_taker"
    d = full["data"]
    assert d["synthetic"] is False and d["exchange"] == "COINBASE" and d["venue"] == "Coinbase Exchange"
    assert d["bars"] == d["bar_count"] == 720 and d["missing_intervals"] == 0
    assert d["first_bar"] == f"{start.isoformat()}T00:00:00Z" and d["last_bar"] == f"{end.isoformat()}T23:00:00Z"
    assert "synthetic" not in full["disclaimer"].lower()
    assert "simulated" in full["disclaimer"].lower() and "hypothetical" in full["disclaimer"].lower()
    assert "Coinbase Exchange" in full["disclaimer"]
    assert full["config"]["currency"] == "USD"
    assert all(v.startswith("COINBASE-") for v in full["charges_versions"])

    # repeat run: served from the candle cache, identical result
    r2 = u.post("/backtests", json={"strategy_id": sid, "start": start.isoformat(), "end": end.isoformat(), "capital": 10000})
    assert r2.json()["result_hash"] == r.json()["result_hash"]
    assert len(cb.calls) == 3, "repeat run must not refetch"


def test_coinbase_4h_aggregates_from_native_1h(fakes):
    cb, _, loader = fakes
    import anyio

    end = _today() - timedelta(days=2)
    start = end - timedelta(days=3)
    bars, info = anyio.run(loader.load, get_instrument("COINBASE:ETHUSD"), "4h", start, end)
    assert len(bars) == 4 * 6 and bars.meta["native_granularity_s"] == 3600
    assert all(c["granularity"] == "3600" for c in cb.calls)
    assert bars.ts[1] - bars.ts[0] == timedelta(hours=4)
    assert float(bars.high[0]) == max(_px(int(bars.ts[0].timestamp()) + k * 3600)[1] for k in range(4))
    assert info.cache == "miss"


def test_coinbase_missing_candles_are_not_padded(fakes):
    _, _, loader = fakes
    import anyio

    end = _today() - timedelta(days=3)
    a = int(datetime(end.year, end.month, end.day, tzinfo=UTC).timestamp())
    loader._coinbase = ProviderClient("coinbase", transport=httpx.MockTransport(FakeCoinbase(drop={a + 3600, a + 7200})))
    bars, _ = anyio.run(loader.load, get_instrument("COINBASE:SOLUSD"), "1h", end, end)
    assert len(bars) == 22 and bars.meta["missing_intervals"] == 2


def test_coinbase_rate_limited_is_503_not_substituted(client, fakes):
    _, _, loader = fakes
    loader._coinbase = ProviderClient("coinbase", transport=httpx.MockTransport(FakeCoinbase(status=429, retry_after="60")))
    loader.cache.clear()
    u = signup(client, "Rl")
    sid = _strategy(u, "COINBASE:SOLUSD")
    end = _today() - timedelta(days=1)
    r = u.post("/backtests", json={"strategy_id": sid, "start": (end - timedelta(days=2)).isoformat(), "end": end.isoformat()})
    assert r.status_code == 503 and "no data was substituted" in r.json()["detail"]
    assert u.get("/backtests").json() == []


def test_coinbase_range_too_long_for_one_run(fakes):
    _, _, loader = fakes
    import anyio

    end = _today() - timedelta(days=1)
    with pytest.raises(CryptoDataError, match="Coinbase requests"):
        anyio.run(loader.load, get_instrument("COINBASE:BTCUSD"), "1m", end - timedelta(days=200), end)


def test_kraken_in_range_backtest(client, fakes):
    _, kr, _ = fakes
    u = signup(client, "Kr")
    sid = _strategy(u, "KRAKEN:BTCUSD")
    end = _today() - timedelta(days=1)
    start = end - timedelta(days=19)  # 480 hourly candles, inside Kraken's 720
    r = u.post("/backtests", json={"strategy_id": sid, "start": start.isoformat(), "end": end.isoformat(), "capital": 5000})
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "completed", r.json()
    assert kr.calls == [{"pair": "XBTUSD", "interval": "60"}]
    full = u.get(f"/backtests/{r.json()['id']}").json()
    assert full["data_source"] == "kraken" and full["data"]["venue"] == "Kraken" and full["data"]["bars"] == 480
    assert "Kraken" in full["disclaimer"] and "synthetic" not in full["disclaimer"].lower()
    assert all(v.startswith("KRAKEN-") for v in full["charges_versions"])


def test_kraken_range_older_than_window_is_422(client, fakes):
    _, kr, _ = fakes
    u = signup(client, "Kr2")
    sid = _strategy(u, "KRAKEN:ETHUSD")
    end = _today() - timedelta(days=1)
    r = u.post("/backtests", json={"strategy_id": sid, "start": (end - timedelta(days=60)).isoformat(), "end": end.isoformat()})
    assert r.status_code == 422
    msg = r.json()["detail"]
    assert "720" in msg and "oldest available bar" in msg and "padded" in msg
    assert len(kr.calls) == 1
    assert u.get("/backtests").json() == [], "no run is recorded for a range the venue cannot supply"


def test_kraken_partial_bucket_timeframe_3m_from_1m(fakes):
    _, kr, loader = fakes
    import anyio

    with pytest.raises(CryptoDataError, match="Kraken"):  # 720 x 1m = 12h: yesterday is out of reach
        anyio.run(loader.load, get_instrument("KRAKEN:SOLUSD"), "3m", _today() - timedelta(days=1), _today())
    assert kr.calls[-1]["interval"] == "1"


def test_instruments_list_and_fee_endpoints(client, user):
    r = user.get("/instruments", params={"q": "BTC"})
    assert r.status_code == 200
    rows = {i["symbol"]: i for i in r.json()}
    assert {"COINBASE:BTCUSD", "KRAKEN:BTCUSD"} <= set(rows)
    assert rows["COINBASE:BTCUSD"]["synthetic"] is False and rows["COINBASE:BTCUSD"]["currency"] == "USD"
    assert r.headers["X-Data-Source"] == "mixed"
    nse = user.get("/instruments", params={"q": "RELIANCE"})
    assert nse.headers["X-Data-Source"] == "synthetic" and all(i["synthetic"] for i in nse.json())
    fees = {f["exchange"]: f for f in client.get("/api/v1/charges/crypto").json()}
    assert fees["COINBASE"]["taker_pct"] == "0.60" and fees["KRAKEN"]["taker_pct"] == "0.80"
    assert fees["COINBASE"]["source_url"] == "https://exchange.coinbase.com/fees"
    # the synthetic /bars endpoint never fabricates crypto prices
    b = user.get("/bars", params={"symbol": "COINBASE:BTCUSD", "timeframe": "1h"})
    assert b.status_code == 422 and "real coinbase exchange data" in b.json()["detail"]


def test_crypto_validation_errors(client, fakes):
    u = signup(client, "Val")
    sid = _strategy(u)
    end = _today() - timedelta(days=1)
    base = {"strategy_id": sid, "start": (end - timedelta(days=2)).isoformat(), "end": end.isoformat()}
    r = u.post("/backtests", json=base | {"charges_model": "india_equity_delivery"})
    assert r.status_code == 422 and "crypto_spot_taker" in r.json()["detail"]
    r = u.post("/backtests", json=base | {"timeframe": "2h"})
    assert r.status_code == 422
    nse = u.post("/strategies", json={"name": "nse", "dsl": EMA_DSL}).json()["id"]
    r = u.post("/backtests", json=base | {"strategy_id": nse, "timeframe": "4h"})
    assert r.status_code == 422
    r = u.post("/backtests", json=base | {"strategy_id": nse, "charges_model": "crypto_spot_taker"})
    assert r.status_code == 422 and "crypto instruments only" in r.json()["detail"]
    acct = u.post("/paper/accounts", json={"name": "Sim", "virtual_capital": 500000}).json()["id"]
    d = u.post("/paper/deployments", json={"account_id": acct, "strategy_id": sid})
    assert d.status_code == 422 and "crypto" in d.json()["detail"].lower()


def test_indian_backtest_still_synthetic_and_labelled(client, fakes):
    cb, kr, _ = fakes
    u = signup(client, "In")
    sid = u.post("/strategies", json={"name": "nse", "dsl": EMA_DSL}).json()["id"]
    end = date.today() - timedelta(days=7)
    r = u.post("/backtests", json={"strategy_id": sid, "start": (end - timedelta(days=20)).isoformat(), "end": end.isoformat()})
    assert r.status_code == 201 and r.json()["status"] == "completed", r.text
    full = u.get(f"/backtests/{r.json()['id']}").json()
    assert full["data_source"] == "synthetic" and full["synthetic"] is True and full["currency"] == "INR"
    assert "synthetic" in full["disclaimer"].lower()
    assert cb.calls == [] and kr.calls == []
