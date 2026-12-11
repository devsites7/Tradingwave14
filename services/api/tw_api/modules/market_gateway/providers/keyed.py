"""Keyed (licensed) market-data vendors. Each is enabled only when its key is present in the environment.

Display/redistribution rights depend on your plan with each vendor and, for exchange data, on exchange licences.
Only enable a vendor for public display once its plan permits it. See README "Market data providers".
"""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from ..catalog import Instrument
from ..http import ProviderClient, UpstreamError
from ..models import Bar, Quote, Status
from .base import TF_SECONDS, Provider, f, resample


def _env(name: str) -> str | None:
    v = os.environ.get(name, "").strip()
    return v or None


def _status(env: str, default: Status = Status.DELAYED) -> Status:
    return Status.LIVE if (_env(env) or "").lower() in ("1", "true", "live", "realtime") else default


# ------------------------------------------------------------------------------------------------ EODHD
class EODHD(Provider):
    name = "eodhd"
    label = "EODHD"
    url = "https://eodhd.com"
    kinds = frozenset({"index", "equity", "fx", "commodity"})
    freshness = 3600.0
    quote_ttl = 60.0
    terms_note = "EODHD real-time endpoint is delayed 15-20 min for most exchanges; display rights per your EODHD plan."
    BASE = "https://eodhd.com/api"

    def __init__(self, client: ProviderClient | None = None) -> None:
        super().__init__(client or ProviderClient("eodhd", min_interval=0.1))
        self.data_status = _status("EODHD_REALTIME")

    def configured(self) -> bool:
        return bool(_env("EODHD_API_KEY"))

    def _p(self, **kw: Any) -> dict[str, Any]:
        return {"api_token": _env("EODHD_API_KEY"), "fmt": "json", **kw}

    async def quotes(self, instruments: Sequence[Instrument]) -> dict[str, Quote]:
        ins = [i for i in instruments if self.supports(i)]
        if not ins:
            return {}
        first, rest = self.sym(ins[0]), [self.sym(i) for i in ins[1:]]
        try:
            d = await self.client.get(f"{self.BASE}/real-time/{first}", params=self._p(**({"s": ",".join(rest)} if rest else {})))
        except UpstreamError:
            return {}
        rows = d if isinstance(d, list) else [d]
        by_code = {str(r.get("code")): r for r in rows if isinstance(r, dict)}
        out: dict[str, Quote] = {}
        for i in ins:
            r = by_code.get(self.sym(i))
            if not r or f(r.get("close")) is None:
                continue
            out[i.id] = self.make_quote(i, price=f(r["close"]), prev_close=f(r.get("previousClose")), change=f(r.get("change")),
                                        change_pct=f(r.get("change_p")), open=f(r.get("open")), high=f(r.get("high")),
                                        low=f(r.get("low")), volume=f(r.get("volume")), as_of=f(r.get("timestamp")),
                                        change_basis="vs previous close")
        return out

    async def bars(self, ins: Instrument, tf: str, limit: int) -> list[Bar] | None:
        sec = TF_SECONDS[tf]
        try:
            if sec >= 86400:
                frm = (datetime.now(UTC) - timedelta(days=int(limit * sec / 86400 * 1.6) + 10)).date().isoformat()
                rows = await self.client.get(f"{self.BASE}/eod/{self.sym(ins)}", params=self._p(period="w" if sec == 604800 else "d", **{"from": frm}))
                bars = [Bar(int(datetime.fromisoformat(r["date"]).replace(tzinfo=UTC).timestamp()), float(r["open"]), float(r["high"]),
                            float(r["low"]), float(r["close"]), float(r.get("volume") or 0)) for r in rows]
            else:
                native = 60 if sec < 300 else 300 if sec < 3600 else 3600
                iv = {60: "1m", 300: "5m", 3600: "1h"}[native]
                frm = int(time.time() - limit * sec * 3)
                rows = await self.client.get(f"{self.BASE}/intraday/{self.sym(ins)}", params=self._p(interval=iv, **{"from": frm}))
                bars = [Bar(int(r["timestamp"]), float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]),
                            float(r.get("volume") or 0)) for r in rows if r.get("open") is not None]
                if native != sec:
                    bars = resample(bars, sec)
        except (UpstreamError, KeyError, TypeError, ValueError):
            return None
        return bars[-limit:]


# ------------------------------------------------------------------------------------------------ Twelve Data
_TD_IV = {60: "1min", 300: "5min", 900: "15min", 1800: "30min", 3600: "1h", 86400: "1day", 604800: "1week"}


class TwelveData(Provider):
    name = "twelvedata"
    label = "Twelve Data"
    url = "https://twelvedata.com"
    kinds = frozenset({"index", "equity", "fx", "commodity"})
    freshness = 3600.0
    quote_ttl = 60.0
    terms_note = "Real-time vs delayed depends on your Twelve Data plan and the exchange; set TWELVEDATA_REALTIME=1 only if licensed."
    BASE = "https://api.twelvedata.com"

    def __init__(self, client: ProviderClient | None = None) -> None:
        super().__init__(client or ProviderClient("twelvedata", min_interval=0.5))
        self.data_status = _status("TWELVEDATA_REALTIME")

    def configured(self) -> bool:
        return bool(_env("TWELVEDATA_API_KEY"))

    @staticmethod
    def _split(sym: str) -> dict[str, str]:
        s, _, ex = sym.partition(":")
        return {"symbol": s, **({"exchange": ex} if ex else {})}

    async def quotes(self, instruments: Sequence[Instrument]) -> dict[str, Quote]:
        out: dict[str, Quote] = {}
        for i in [i for i in instruments if self.supports(i)]:
            try:
                r = await self.client.get(f"{self.BASE}/quote", params={**self._split(self.sym(i)), "apikey": _env("TWELVEDATA_API_KEY")})
            except UpstreamError:
                continue
            if not isinstance(r, dict) or r.get("status") == "error" or f(r.get("close")) is None:
                continue
            out[i.id] = self.make_quote(i, price=f(r["close"]), prev_close=f(r.get("previous_close")), change=f(r.get("change")),
                                        change_pct=f(r.get("percent_change")), open=f(r.get("open")), high=f(r.get("high")),
                                        low=f(r.get("low")), volume=f(r.get("volume")),
                                        as_of=f(r.get("last_quote_at")) or f(r.get("timestamp")), change_basis="vs previous close")
        return out

    async def bars(self, ins: Instrument, tf: str, limit: int) -> list[Bar] | None:
        sec = TF_SECONDS[tf]
        native = sec if sec in _TD_IV else 60 if sec == 180 else 900
        try:
            d = await self.client.get(f"{self.BASE}/time_series", params={**self._split(self.sym(ins)), "interval": _TD_IV[native],
                                      "outputsize": min(5000, limit * (sec // native)), "timezone": "UTC",
                                      "apikey": _env("TWELVEDATA_API_KEY")})
            vals = d.get("values") or []
            bars = [Bar(int(datetime.fromisoformat(v["datetime"]).replace(tzinfo=UTC).timestamp()), float(v["open"]), float(v["high"]),
                        float(v["low"]), float(v["close"]), float(v.get("volume") or 0)) for v in vals][::-1]
        except (UpstreamError, KeyError, TypeError, ValueError, AttributeError):
            return None
        if native != sec:
            bars = resample(bars, sec)
        return bars[-limit:]


# ------------------------------------------------------------------------------------------------ Finnhub
_FH_RES = {60: "1", 300: "5", 900: "15", 1800: "30", 3600: "60", 86400: "D", 604800: "W"}


class Finnhub(Provider):
    name = "finnhub"
    label = "Finnhub"
    url = "https://finnhub.io"
    kinds = frozenset({"index", "equity"})
    freshness = 3600.0
    quote_ttl = 30.0
    terms_note = "Index quotes and candles need a Finnhub plan that includes them; public display per your Finnhub licence."
    BASE = "https://finnhub.io/api/v1"

    def __init__(self, client: ProviderClient | None = None) -> None:
        super().__init__(client or ProviderClient("finnhub", min_interval=1.05))   # free tier: 60 calls/min
        self.data_status = _status("FINNHUB_REALTIME")

    def configured(self) -> bool:
        return bool(_env("FINNHUB_API_KEY"))

    async def quotes(self, instruments: Sequence[Instrument]) -> dict[str, Quote]:
        out: dict[str, Quote] = {}
        for i in [i for i in instruments if self.supports(i)]:
            try:
                r = await self.client.get(f"{self.BASE}/quote", params={"symbol": self.sym(i), "token": _env("FINNHUB_API_KEY")})
            except UpstreamError:
                continue
            if not isinstance(r, dict) or not f(r.get("c")) or not r.get("t"):
                continue   # Finnhub returns zeros for symbols outside the plan: never show those
            out[i.id] = self.make_quote(i, price=f(r["c"]), change=f(r.get("d")), change_pct=f(r.get("dp")), prev_close=f(r.get("pc")),
                                        open=f(r.get("o")), high=f(r.get("h")), low=f(r.get("l")), as_of=f(r.get("t")),
                                        change_basis="vs previous close")
        return out

    async def bars(self, ins: Instrument, tf: str, limit: int) -> list[Bar] | None:
        sec = TF_SECONDS[tf]
        native = sec if sec in _FH_RES else 60 if sec == 180 else 900
        now = int(time.time())
        try:
            d = await self.client.get(f"{self.BASE}/stock/candle", params={"symbol": self.sym(ins), "resolution": _FH_RES[native],
                                      "from": now - limit * sec * 3, "to": now, "token": _env("FINNHUB_API_KEY")})
            if d.get("s") != "ok":
                return None
            bars = [Bar(int(t), float(o), float(h), float(lo), float(c), float(v))
                    for t, o, h, lo, c, v in zip(d["t"], d["o"], d["h"], d["l"], d["c"], d["v"], strict=False)]
        except (UpstreamError, KeyError, TypeError, ValueError, AttributeError):
            return None
        if native != sec:
            bars = resample(bars, sec)
        return bars[-limit:]


# ------------------------------------------------------------------------------------------------ Angel One SmartAPI
class AngelOne(Provider):
    """Broker market data through a platform SmartAPI session.

    Broker data is licensed for the account holder's own use; showing it to public visitors needs the broker's and
    exchanges' permission. The adapter therefore stays off unless ``ANGELONE_MD_PUBLIC_DISPLAY_PERMITTED=true`` is set
    alongside the credentials, which records that this permission exists.
    """

    name = "angelone"
    label = "Angel One SmartAPI"
    url = "https://smartapi.angelbroking.com"
    kinds = frozenset({"index", "equity", "commodity"})
    freshness = 300.0
    quote_ttl = 15.0
    terms_note = "Requires ANGELONE_MD_PUBLIC_DISPLAY_PERMITTED=true, recording that broker/exchange permission for public display exists."

    def __init__(self, client: ProviderClient | None = None) -> None:
        super().__init__(client or ProviderClient("angelone", min_interval=0.11))
        self.data_status = _status("ANGELONE_REALTIME", Status.LIVE)
        self._adapter: Any = None
        self._lock = asyncio.Lock()

    def configured(self) -> bool:
        need = ("ANGELONE_API_KEY", "ANGELONE_CLIENT_CODE", "ANGELONE_PIN", "ANGELONE_TOTP_SECRET")
        return all(_env(n) for n in need) and (_env("ANGELONE_MD_PUBLIC_DISPLAY_PERMITTED") or "").lower() == "true"

    def _session(self) -> Any:
        from wave_core.brokers.angelone import AngelOneAdapter

        if self._adapter is None or not self._adapter.session_valid():
            a = AngelOneAdapter(_env("ANGELONE_API_KEY") or "", _env("ANGELONE_CLIENT_CODE"))
            a.login(_env("ANGELONE_PIN") or "", totp_secret=_env("ANGELONE_TOTP_SECRET"))
            self._adapter = a
        return self._adapter

    async def quotes(self, instruments: Sequence[Instrument]) -> dict[str, Quote]:
        out: dict[str, Quote] = {}
        ins = [i for i in instruments if self.supports(i)]
        if not ins or not self.client.available():
            return out
        async with self._lock:
            try:
                adapter = await asyncio.to_thread(self._session)
            except Exception as exc:  # noqa: BLE001
                self.client._fail(f"login: {type(exc).__name__}")
                return out
            for i in ins:
                try:
                    r = await asyncio.to_thread(adapter.quote, self.sym(i))
                except Exception as exc:  # noqa: BLE001
                    self.client.health.last_error = f"{i.id}: {type(exc).__name__}"
                    continue
                out[i.id] = self.make_quote(i, price=f(r.get("ltp")), prev_close=f(r.get("close")), open=f(r.get("open")),
                                            high=f(r.get("high")), low=f(r.get("low")), as_of=self.now(),
                                            change_basis="vs previous close")
            if out:
                self.client._ok()
        return out


# ------------------------------------------------------------------------------------------------ TrueData (placeholder)
class TrueData(Provider):
    """Adapter slot for TrueData (NSE / NFO / BSE / MCX).

    TrueData's free Workspace is a desktop product for manual, delayed-data demonstrations; it does not include API
    access. This adapter therefore returns nothing until (a) TrueData grants written API access and public-display
    permission, (b) that permission is documented in ``MARKET_PROVIDER_PERMISSIONS`` and (c) the vendor's documented
    API is implemented here. Until then Indian instruments stay ``awaiting_feed`` with null prices.
    """

    name = "truedata"
    label = "TrueData"
    url = "https://www.truedata.in"
    kinds = frozenset({"index", "equity", "future", "option", "commodity"})
    freshness = 300.0
    quote_ttl = 15.0
    terms_note = "Not integrated: requires written API and public-display permission from TrueData."

    def __init__(self, client: ProviderClient | None = None) -> None:
        super().__init__(client or ProviderClient("truedata", min_interval=0.2))
        self.data_status = _status("TRUEDATA_REALTIME")

    def configured(self) -> bool:
        return bool(_env("TRUEDATA_API_USER") and _env("TRUEDATA_API_PASSWORD"))

    async def quotes(self, instruments: Sequence[Instrument]) -> dict[str, Quote]:
        return {}   # intentionally empty until the licensed API integration exists
