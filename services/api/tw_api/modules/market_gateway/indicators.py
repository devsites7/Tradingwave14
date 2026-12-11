"""Server-side indicators for chart overlays, computed with wave-core's tested, causal implementations."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
from wave_core.indicators import core as ind

from .models import Bar

MAX_SPECS = 8


def _clean(a: Any) -> list[float | None]:
    return [None if (x is None or (isinstance(x, float) and math.isnan(x))) else round(float(x), 6) for x in a]


def _int(parts: list[str], i: int, default: int, lo: int = 1, hi: int = 500) -> int:
    try:
        return max(lo, min(hi, int(parts[i])))
    except (IndexError, ValueError):
        return default


def _flt(parts: list[str], i: int, default: float) -> float:
    try:
        return max(0.1, min(10.0, float(parts[i])))
    except (IndexError, ValueError):
        return default


def compute(bars: Sequence[Bar], specs: Sequence[str], tz: str = "UTC") -> dict[str, dict[str, list[float | None]]]:
    if not bars:
        return {}
    o = np.array([b.o for b in bars], dtype=np.float64)  # noqa: F841 - kept for future overlays
    h = np.array([b.h for b in bars], dtype=np.float64)
    lo = np.array([b.l for b in bars], dtype=np.float64)
    c = np.array([b.c for b in bars], dtype=np.float64)
    v = np.array([b.v for b in bars], dtype=np.float64)
    out: dict[str, dict[str, list[float | None]]] = {}
    for spec in list(dict.fromkeys(s.strip().lower() for s in specs if s.strip()))[:MAX_SPECS]:
        p = spec.split(":")
        name = p[0]
        if name == "ema":
            out[spec] = {"value": _clean(ind.ema(c, _int(p, 1, 20)))}
        elif name == "sma":
            out[spec] = {"value": _clean(ind.sma(c, _int(p, 1, 50)))}
        elif name == "rsi":
            out[spec] = {"value": _clean(ind.rsi(c, _int(p, 1, 14)))}
        elif name == "macd":
            m = ind.macd(c, _int(p, 1, 12), _int(p, 2, 26), _int(p, 3, 9))
            out[spec] = {k: _clean(val) for k, val in m.items()}
        elif name in ("bb", "bollinger"):
            m = ind.bollinger(c, _int(p, 1, 20), _flt(p, 2, 2.0))
            out[spec] = {k: _clean(val) for k, val in m.items()}
        elif name == "supertrend":
            m = ind.supertrend(h, lo, c, _int(p, 1, 10), _flt(p, 2, 3.0))
            out[spec] = {k: _clean(val) for k, val in m.items()}
        elif name == "vwap":
            if float(v.sum()) <= 0:
                continue   # no volume from the source: VWAP is undefined, so it is omitted rather than faked
            zone = ZoneInfo(tz)
            days = np.array([datetime.fromtimestamp(b.t, UTC).astimezone(zone).toordinal() for b in bars], dtype=np.int64)
            out[spec] = {"value": _clean(ind.vwap(h, lo, c, v, days))}
    return out
