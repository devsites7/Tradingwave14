"""ECB euro foreign-exchange reference rates via Frankfurter (no key). Daily reference fixes, not tradable quotes."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta

from ..catalog import Instrument
from ..http import ProviderClient, UpstreamError
from ..models import Bar, Quote, Status
from .base import Provider, f, resample

FR = "https://api.frankfurter.dev/v1"


def _ts(d: str) -> float:
    # ECB fixes are published around 16:00 CET on each TARGET business day
    return datetime.fromisoformat(d).replace(hour=15, tzinfo=UTC).timestamp()


class Frankfurter(Provider):
    name = "frankfurter"
    label = "ECB reference rates via Frankfurter"
    url = "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html"
    data_status = Status.DAILY_REFERENCE
    kinds = frozenset({"fx"})
    venue = "European Central Bank (reference rate)"
    freshness = 4 * 86400.0      # weekends + holidays between fixes
    quote_ttl = 1800.0
    terms_note = ("Euro foreign exchange reference rates published by the European Central Bank (source: ECB), served by "
                  "Frankfurter. Non-EUR crosses are derived from the EUR rates by Frankfurter. Daily reference, not a live quote.")

    def __init__(self, client: ProviderClient | None = None) -> None:
        super().__init__(client or ProviderClient("frankfurter", min_interval=0.2))

    async def _series(self, base: str, symbols: list[str], days: int) -> dict[str, dict[str, float]]:
        start = (date.today() - timedelta(days=days)).isoformat()
        d = await self.client.get(f"{FR}/{start}..", params={"base": base, "symbols": ",".join(symbols)})
        return d.get("rates") or {}

    async def quotes(self, instruments: Sequence[Instrument]) -> dict[str, Quote]:
        by_base: dict[str, list[Instrument]] = defaultdict(list)
        for i in instruments:
            if self.supports(i):
                by_base[self.sym(i).split("/")[0]].append(i)
        out: dict[str, Quote] = {}
        for base, ins in by_base.items():
            try:
                rates = await self._series(base, [self.sym(i).split("/")[1] for i in ins], 12)
            except UpstreamError:
                continue
            dates = sorted(rates)
            if not dates:
                continue
            last, prev = dates[-1], (dates[-2] if len(dates) > 1 else None)
            for i in ins:
                quote_ccy = self.sym(i).split("/")[1]
                px = f(rates[last].get(quote_ccy))
                pc = f(rates[prev].get(quote_ccy)) if prev else None
                if px is None:
                    continue
                out[i.id] = self.make_quote(i, price=px, prev_close=pc, as_of=_ts(last), change_basis="vs previous ECB fix",
                                            note=f"ECB reference rate of {last}")
        return out

    def supports_tf(self, tf: str) -> bool:
        return tf in ("1d", "1w")   # reference rates are daily only

    async def bars(self, ins: Instrument, tf: str, limit: int) -> list[Bar] | None:
        if tf not in ("1d", "1w"):
            return None
        base, q = self.sym(ins).split("/")
        try:
            rates = await self._series(base, [q], 400 if tf == "1d" else 2000)
        except UpstreamError:
            return None
        bars = [Bar(int(_ts(d)), v, v, v, v, 0.0) for d in sorted(rates) if (v := f(rates[d].get(q))) is not None]
        if tf == "1w":
            bars = resample(bars, 604800)
        return bars[-limit:]

