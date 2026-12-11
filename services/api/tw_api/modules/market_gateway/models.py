from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Status(str, Enum):
    LIVE = "live"                    # real-time from the source (streamed or polled within seconds)
    DELAYED = "delayed"              # source publishes with an exchange/vendor delay
    DAILY_REFERENCE = "daily_reference"  # official once-a-day reference fix (e.g. ECB); never a live quote
    MARKET_CLOSED = "market_closed"  # real last value; the instrument's market is closed now
    STALE = "stale"                  # real value, but older than the freshness budget for its status
    AWAITING_FEED = "awaiting_feed"  # no licensed provider configured: no number is shown
    OFFLINE = "offline"              # provider configured but unreachable and nothing cached


@dataclass
class Quote:
    id: str
    price: float | None = None
    change: float | None = None
    change_pct: float | None = None
    prev_close: float | None = None
    open: float | None = None
    high: float | None = None
    low: float | None = None
    volume: float | None = None
    as_of: float | None = None          # unix seconds when the source says the value was true
    fetched_at: float | None = None     # unix seconds when the gateway received it
    status: Status = Status.AWAITING_FEED
    source: str | None = None
    source_url: str | None = None
    change_basis: str | None = None     # e.g. "prev close", "24h rolling", "prev ECB fix"
    note: str | None = None
    provider: str | None = None         # provider id (coinbase, kraken, frankfurter, ...)
    venue: str | None = None            # exchange/venue the price was printed on (e.g. "Coinbase Exchange", "Kraken", "ECB")

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> Quote:
        d = dict(d)
        d["status"] = Status(d.get("status", "awaiting_feed"))
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class Bar:
    t: int      # unix seconds, bar open
    o: float
    h: float
    l: float
    c: float
    v: float = 0.0


@dataclass
class NewsItem:
    id: str
    title: str
    url: str
    source: str
    published_at: float
    category: str
    region: str
    tags: list[str] = field(default_factory=list)
    summary: str | None = None      # only when the provider licenses summaries
    image: str | None = None        # only when the provider licenses thumbnails
    provider: str = ""


@dataclass
class CalendarEvent:
    id: str
    title: str
    country: str
    time: float                     # unix seconds (UTC)
    importance: str                 # low / medium / high
    actual: str | None = None
    forecast: str | None = None
    previous: str | None = None
    unit: str | None = None
    provider: str = ""


@dataclass
class ProviderHealth:
    name: str
    configured: bool
    state: str = "idle"            # idle / ok / backoff / disabled
    last_success: float | None = None
    last_error: str | None = None
    failures: int = 0
    backoff_until: float | None = None
    calls: int = 0
    errors_total: int = 0
    rate_limited_until: float | None = None
    rate_limit_hits: int = 0
    latency_ms_avg: float | None = None
    extra: dict[str, Any] = field(default_factory=dict)
