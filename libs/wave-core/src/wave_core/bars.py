"""Columnar OHLCV container shared by indicators and engines."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
from numpy.typing import NDArray

IST = timezone(timedelta(hours=5, minutes=30), name="IST")

TIMEFRAME_MINUTES: dict[str, int] = {
    "1m": 1,
    "3m": 3,
    "5m": 5,
    "10m": 10,
    "15m": 15,
    "30m": 30,
    "1h": 60,
    "1d": 375,  # one NSE equity session (09:15-15:30)
}


# Real exchange (crypto, 24x7) bars: fixed-length UTC buckets; "1d" is one UTC calendar day.
# Only crypto instruments may use "4h" (it does not divide the 375-minute NSE session).
CRYPTO_TIMEFRAME_SECONDS: dict[str, int] = {
    "1m": 60,
    "3m": 180,
    "5m": 300,
    "10m": 600,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "4h": 14400,
    "1d": 86400,
}
ALL_TIMEFRAMES: tuple[str, ...] = tuple(dict.fromkeys([*TIMEFRAME_MINUTES, *CRYPTO_TIMEFRAME_SECONDS]))


def timeframe_minutes(tf: str) -> int:
    try:
        return TIMEFRAME_MINUTES[tf]
    except KeyError as exc:  # pragma: no cover - validated upstream
        raise ValueError(f"unsupported timeframe {tf!r}") from exc


@dataclass(frozen=True)
class Bars:
    """Bars sorted by time. ``ts`` is the bar *open* time (IST-aware).

    ``close_ts`` is when the bar completes, i.e. the earliest moment a signal
    computed from it may be acted on.
    """

    ts: list[datetime]
    close_ts: list[datetime]
    open: NDArray[np.float64]
    high: NDArray[np.float64]
    low: NDArray[np.float64]
    close: NDArray[np.float64]
    volume: NDArray[np.float64]
    day_id: NDArray[np.int64]
    timeframe: str
    synthetic: bool = False
    meta: dict[str, Any] = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.ts)

    def __post_init__(self) -> None:
        n = len(self.ts)
        for name in ("open", "high", "low", "close", "volume", "day_id"):
            if len(getattr(self, name)) != n:
                raise ValueError(f"column {name} length mismatch")
        if any(self.ts[i] >= self.ts[i + 1] for i in range(n - 1)):
            raise ValueError("bars must be strictly increasing in time")

    def head(self, n: int) -> Bars:
        """First ``n`` bars (used by causality tests and the paper engine)."""
        return Bars(
            ts=self.ts[:n],
            close_ts=self.close_ts[:n],
            open=self.open[:n],
            high=self.high[:n],
            low=self.low[:n],
            close=self.close[:n],
            volume=self.volume[:n],
            day_id=self.day_id[:n],
            timeframe=self.timeframe,
            synthetic=self.synthetic,
            meta=dict(self.meta),
        )

    @classmethod
    def from_records(
        cls,
        records: Iterable[Mapping[str, Any]],
        timeframe: str,
        synthetic: bool = False,
    ) -> Bars:
        rows = list(records)
        ts = [_as_ist(r["ts"]) for r in rows]
        step = timedelta(minutes=timeframe_minutes(timeframe))
        if timeframe == "1d":
            close_ts = [t.replace(hour=15, minute=30) for t in ts]
        else:
            close_ts = [t + step for t in ts]
        return cls(
            ts=ts,
            close_ts=close_ts,
            open=np.array([float(r["o"]) for r in rows], dtype=np.float64),
            high=np.array([float(r["h"]) for r in rows], dtype=np.float64),
            low=np.array([float(r["l"]) for r in rows], dtype=np.float64),
            close=np.array([float(r["c"]) for r in rows], dtype=np.float64),
            volume=np.array([float(r.get("v", 0)) for r in rows], dtype=np.float64),
            day_id=np.array([t.date().toordinal() for t in ts], dtype=np.int64),
            timeframe=timeframe,
            synthetic=synthetic,
        )

    def to_records(self) -> list[dict[str, Any]]:
        return [
            {
                "ts": self.ts[i].isoformat(),
                "o": float(self.open[i]),
                "h": float(self.high[i]),
                "l": float(self.low[i]),
                "c": float(self.close[i]),
                "v": int(self.volume[i]),
            }
            for i in range(len(self))
        ]


def bars_from_exchange_candles(
    candles: Iterable[tuple[int, float, float, float, float, float]],
    timeframe: str,
    meta: dict[str, Any] | None = None,
) -> Bars:
    """Real exchange candles ``(open_time_unix_utc, o, h, l, c, v)`` -> ``Bars`` (``synthetic=False``).

    Times stay in UTC; ``close_ts`` = open + timeframe (a "1d" bar is one UTC calendar day) and ``day_id`` is
    the UTC date, so daily statistics follow the UTC day. Candles are validated, never repaired or padded.
    """
    sec = CRYPTO_TIMEFRAME_SECONDS[timeframe]
    rows = sorted(candles, key=lambda r: r[0])
    for r in rows:
        t, o, h, lo, c, _v = r
        if t % sec:
            raise ValueError(f"candle at {t} is not aligned to {timeframe}")
        if min(o, h, lo, c) <= 0 or h < max(o, c, lo) or lo > min(o, c, h):
            raise ValueError(f"inconsistent OHLC from exchange at {datetime.fromtimestamp(t, timezone.utc).isoformat()}")
    ts = [datetime.fromtimestamp(r[0], timezone.utc) for r in rows]
    step = timedelta(seconds=sec)
    return Bars(
        ts=ts,
        close_ts=[t + step for t in ts],
        open=np.array([float(r[1]) for r in rows], dtype=np.float64),
        high=np.array([float(r[2]) for r in rows], dtype=np.float64),
        low=np.array([float(r[3]) for r in rows], dtype=np.float64),
        close=np.array([float(r[4]) for r in rows], dtype=np.float64),
        volume=np.array([float(r[5]) for r in rows], dtype=np.float64),
        day_id=np.array([t.date().toordinal() for t in ts], dtype=np.int64),
        timeframe=timeframe,
        synthetic=False,
        meta=dict(meta or {}),
    )


def _as_ist(t: Any) -> datetime:
    if isinstance(t, str):
        t = datetime.fromisoformat(t)
    if not isinstance(t, datetime):
        raise TypeError("ts must be datetime or ISO string")
    if t.tzinfo is None:
        raise ValueError("naive timestamps are ambiguous; pass tz-aware values")
    return t.astimezone(IST)
