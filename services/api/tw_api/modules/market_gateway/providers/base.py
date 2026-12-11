from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from ..catalog import Instrument
from ..http import ProviderClient
from ..models import Bar, Quote, Status

# Gateway timeframes -> seconds
TF_SECONDS = {"1m": 60, "3m": 180, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400, "1w": 604800}


def resample(bars: Sequence[Bar], seconds: int) -> list[Bar]:
    """Aggregate ascending bars into ``seconds`` buckets (weeks start Monday 00:00 UTC)."""
    out: list[Bar] = []
    for b in bars:
        if seconds == 604800:
            key = b.t - ((b.t // 86400 + 3) % 7) * 86400 - b.t % 86400  # 1970-01-01 was a Thursday
        else:
            key = b.t - b.t % seconds
        if out and out[-1].t == key:
            o = out[-1]
            o.h, o.l, o.c, o.v = max(o.h, b.h), min(o.l, b.l), b.c, o.v + b.v
        else:
            out.append(Bar(key, b.o, b.h, b.l, b.c, b.v))
    return out


def f(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


class Provider:
    name = "base"
    label = "Provider"
    url = ""
    data_status = Status.DELAYED
    kinds: frozenset[str] = frozenset()
    freshness = 900.0           # seconds a value may age before it is reported stale
    quote_ttl = 30.0            # cache seconds for snapshots
    terms_note = ""
    venue = ""                  # where prices are printed (exchange / publisher); "" = the instrument's own exchange

    def __init__(self, client: ProviderClient | None = None) -> None:
        self.client = client or ProviderClient(self.name)
        self.client.health.configured = self.configured()

    def configured(self) -> bool:
        return True

    def now(self) -> float:
        return float(self.client._clock())

    def supports(self, ins: Instrument) -> bool:
        return self.name in ins.symbols

    def sym(self, ins: Instrument) -> str:
        return ins.symbols[self.name]

    def make_quote(self, ins: Instrument, **kw: Any) -> Quote:
        kw.setdefault("provider", self.name)
        kw.setdefault("venue", self.venue or None)
        q = Quote(id=ins.id, status=self.data_status, source=self.label, source_url=self.url, fetched_at=self.now(), **kw)
        if q.change is None and q.price is not None and q.prev_close:
            q.change = q.price - q.prev_close
        if q.change_pct is None and q.change is not None and q.prev_close:
            q.change_pct = q.change / q.prev_close * 100
        return q

    async def quotes(self, instruments: Sequence[Instrument]) -> dict[str, Quote]:
        raise NotImplementedError

    async def bars(self, ins: Instrument, tf: str, limit: int) -> list[Bar] | None:
        return None

    def supports_tf(self, tf: str) -> bool:
        return type(self).bars is not Provider.bars

    def describe(self) -> dict[str, Any]:
        h = self.client.health
        return {"name": self.name, "label": self.label, "url": self.url, "configured": self.configured(),
                "data_status": self.data_status.value, "kinds": sorted(self.kinds), "state": h.state if self.configured() else "not_configured",
                "last_success": h.last_success, "last_error": h.last_error, "failures": h.failures,
                "backoff_until": h.backoff_until, "calls": h.calls, "terms": self.terms_note or None,
                "errors_total": h.errors_total, "latency_ms_avg": h.latency_ms_avg, "rate_limit_hits": h.rate_limit_hits,
                "rate_limited": bool(h.rate_limited_until and h.rate_limited_until > self.now()),
                "rate_limited_until": h.rate_limited_until, "venue": self.venue or None}
