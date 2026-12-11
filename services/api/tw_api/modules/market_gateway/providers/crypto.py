"""Public exchange market data (no key): Coinbase Exchange (primary) and Kraken (fallback). Real-time."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime

from ..catalog import Instrument
from ..http import ProviderClient, UpstreamError
from ..models import Bar, Quote, Status
from .base import TF_SECONDS, Provider, f, resample

CB = "https://api.exchange.coinbase.com"
_CB_NATIVE = {60, 300, 900, 3600, 21600, 86400}
# timeframes Coinbase has no native granularity for -> granularity they are built from
_CB_BUILD = {180: 60, 1800: 900, 14400: 3600, 604800: 86400}


class Coinbase(Provider):
    name = "coinbase"
    label = "Coinbase Exchange"
    url = "https://exchange.coinbase.com"
    data_status = Status.LIVE
    kinds = frozenset({"crypto"})
    freshness = 120.0
    quote_ttl = 10.0
    terms_note = "Public market data from Coinbase Exchange, shown with attribution."
    venue = "Coinbase Exchange"

    def __init__(self, client: ProviderClient | None = None) -> None:
        super().__init__(client or ProviderClient("coinbase", min_interval=0.12))

    async def _one(self, ins: Instrument) -> Quote | None:
        try:
            s = await self.client.get(f"{CB}/products/{self.sym(ins)}/stats")
        except UpstreamError:
            return None
        last, opn = f(s.get("last")), f(s.get("open"))
        if last is None:
            return None
        return self.make_quote(ins, price=last, prev_close=opn, open=opn, high=f(s.get("high")), low=f(s.get("low")),
                               volume=f(s.get("volume")), as_of=self.now(), change_basis="24h rolling")

    async def quotes(self, instruments: Sequence[Instrument]) -> dict[str, Quote]:
        res = await asyncio.gather(*(self._one(i) for i in instruments))
        return {q.id: q for q in res if q}

    async def _candles(self, product: str, gran: int, end: float | None = None) -> list[Bar]:
        params: dict[str, str | int] = {"granularity": gran}
        if end:
            params["end"] = datetime.fromtimestamp(end, UTC).isoformat()
            params["start"] = datetime.fromtimestamp(end - gran * 300, UTC).isoformat()
        rows = await self.client.get(f"{CB}/products/{product}/candles", params=params)
        # [time, low, high, open, close, volume], newest first
        return [Bar(int(r[0]), float(r[3]), float(r[2]), float(r[1]), float(r[4]), float(r[5])) for r in rows][::-1]

    async def bars(self, ins: Instrument, tf: str, limit: int) -> list[Bar] | None:
        sec = TF_SECONDS[tf]
        gran = sec if sec in _CB_NATIVE else _CB_BUILD[sec]
        factor = sec // gran
        pages = min(4, max(1, -(-limit * factor // 300)))
        out: list[Bar] = []
        end: float | None = None
        for _ in range(pages):
            try:
                chunk = await self._candles(self.sym(ins), gran, end)
            except UpstreamError:
                if out:
                    break
                return None
            if not chunk:
                break
            out = chunk + out
            end = chunk[0].t
        seen: set[int] = set()
        out = [b for b in sorted(out, key=lambda b: b.t) if not (b.t in seen or seen.add(b.t))]
        if factor > 1:
            out = resample(out, sec)
        return out[-limit:]


KR = "https://api.kraken.com/0/public"
_KR_IV = {60: 1, 300: 5, 900: 15, 1800: 30, 3600: 60, 14400: 240, 86400: 1440, 604800: 10080}


class Kraken(Provider):
    name = "kraken"
    label = "Kraken"
    url = "https://www.kraken.com"
    data_status = Status.LIVE
    kinds = frozenset({"crypto"})
    freshness = 120.0
    quote_ttl = 10.0
    terms_note = "Public market data from Kraken, shown with attribution."
    venue = "Kraken"

    def __init__(self, client: ProviderClient | None = None) -> None:
        super().__init__(client or ProviderClient("kraken", min_interval=1.0))

    async def quotes(self, instruments: Sequence[Instrument]) -> dict[str, Quote]:
        ins = [i for i in instruments if self.supports(i)]
        if not ins:
            return {}
        try:
            d = await self.client.get(f"{KR}/Ticker", params={"pair": ",".join(self.sym(i) for i in ins)})
        except UpstreamError:
            return {}
        res = d.get("result") or {}
        out: dict[str, Quote] = {}
        for i in ins:
            want = self.sym(i).replace("USD", "")
            row = next((v for k, v in res.items() if k.endswith("USD") and (want in k or (want == "XBT" and "XBT" in k))), None)
            if not row:
                continue
            last, opn = f(row["c"][0]), f(row.get("o"))
            out[i.id] = self.make_quote(i, price=last, prev_close=opn, open=opn, high=f(row["h"][1]), low=f(row["l"][1]),
                                        volume=f(row["v"][1]), as_of=self.now(), change_basis="since 00:00 UTC")
        return out

    async def bars(self, ins: Instrument, tf: str, limit: int) -> list[Bar] | None:
        sec = TF_SECONDS[tf]
        native = sec if sec in _KR_IV else 60
        try:
            d = await self.client.get(f"{KR}/OHLC", params={"pair": self.sym(ins), "interval": _KR_IV[native]})
        except UpstreamError:
            return None
        rows = next((v for k, v in (d.get("result") or {}).items() if k != "last"), [])
        bars = [Bar(int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[6])) for r in rows]
        if native != sec:
            bars = resample(bars, sec)
        return bars[-limit:]
