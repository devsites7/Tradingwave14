"""The gateway: provider chains with fallback, single-flight cached snapshots, freshness labelling, bars, movers,
news, calendar and sessions. Never fabricates: when no source answers, values are ``None`` with an explicit status."""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Iterable, Sequence
from dataclasses import asdict
from typing import Any

from . import sessions
from .cache import Cache, make_cache
from .catalog import (
    CRYPTO_SCANNER,
    Instrument,
    catalog,
    crypto_scanner_instrument,
    venue_instrument,
)
from .indicators import compute
from .models import Bar, Quote, Status
from .policy import Policy, permission
from .providers.base import TF_SECONDS, Provider
from .providers.crypto import Coinbase, Kraken
from .providers.fx import Frankfurter
from .providers.keyed import EODHD, AngelOne, Finnhub, TrueData, TwelveData
from .providers.news import CalendarSource, FinnhubNews, RssNews
from .universes import NAMES, universe

DEFAULT_ORDER = "truedata,eodhd,twelvedata,finnhub,coinbase,kraken,frankfurter,angelone"
BAR_TTL = {"1m": 15, "3m": 30, "5m": 45, "15m": 90, "30m": 120, "1h": 300, "4h": 600, "1d": 900, "1w": 3600}
LAST_GOOD_TTL = 7 * 86400
AWAITING_NOTE = "No permitted feed is configured for this instrument yet."


def default_providers() -> list[Provider]:
    all_p: dict[str, Provider] = {p.name: p for p in (TrueData(), AngelOne(), EODHD(), TwelveData(), Finnhub(), Coinbase(), Kraken(), Frankfurter())}
    order = [s.strip() for s in os.environ.get("MARKET_PROVIDER_ORDER", DEFAULT_ORDER).split(",") if s.strip()]
    return [all_p[n] for n in order if n in all_p] + [p for n, p in all_p.items() if n not in order]


class Gateway:
    def __init__(self, cache: Cache | None = None, providers: list[Provider] | None = None, *, rss: RssNews | None = None,
                 finnhub_news: FinnhubNews | None = None, calendar: CalendarSource | None = None, clock: Any = time.time) -> None:
        self.cache = cache or make_cache(os.environ.get("REDIS_URL"))
        self.providers = providers if providers is not None else default_providers()
        self.cat = catalog()
        self.rss = rss or RssNews()
        self.fh_news = finnhub_news or FinnhubNews()
        self.calendar_src = calendar or CalendarSource()
        self.clock = clock
        self.policy = Policy(self.cache)
        self._locks: dict[str, asyncio.Lock] = {}

    # ------------------------------------------------------------------ helpers
    def _lock(self, key: str) -> asyncio.Lock:
        if key not in self._locks:
            self._locks[key] = asyncio.Lock()
        return self._locks[key]

    def chain(self, ins: Instrument) -> list[Provider]:
        """Providers allowed to serve this instrument to PUBLIC visitors, in priority order."""
        return [p for p in self.providers if p.configured() and p.supports(ins) and self.policy.public_ok(p.name)]

    def provider(self, name: str) -> Provider | None:
        return next((p for p in self.providers if p.name == name), None)

    def resolve(self, ids: Iterable[str]) -> list[Instrument]:
        out = []
        for i in ids:
            if "@" in i:
                base_id, venue = i.upper().split("@", 1)
                base = self.cat.get(base_id)
                pinned = venue_instrument(base, venue) if base else None
                if pinned is not None:
                    out.append(pinned)
                continue
            ins = self.cat.get(i.upper())
            if ins is None and i.upper().endswith("USD") and i.upper()[:-3] in CRYPTO_SCANNER:
                ins = crypto_scanner_instrument(i.upper()[:-3])
            if ins is not None:
                out.append(ins)
        return out

    def _label(self, ins: Instrument, q: Quote, provider: Provider | None, market: dict[str, Any]) -> Quote:
        """Status rules, in order:
        * no value -> AWAITING_FEED / OFFLINE stay as they are;
        * a daily reference fix stays DAILY_REFERENCE (stale only when the fix itself is overdue);
        * market not open (closed, holiday, weekend, pre-open, break) -> MARKET_CLOSED, value is the last one printed;
        * market open but value older than the provider's freshness budget -> STALE."""
        if q.status in (Status.AWAITING_FEED, Status.OFFLINE) or q.as_of is None or q.price is None:
            return q
        budget = provider.freshness if provider else 900.0
        age = self.clock() - q.as_of
        if q.status == Status.DAILY_REFERENCE:
            if age > budget:
                q.status = Status.STALE
            return q
        if market.get("state") not in (None, "open") and market.get("mode") != "24x7":
            if q.status in (Status.LIVE, Status.DELAYED):
                q.status = Status.MARKET_CLOSED
            return q
        if age > budget:
            q.status = Status.STALE
        return q

    def _decorate(self, ins: Instrument, q: Quote, market: dict[str, Any]) -> dict[str, Any]:
        d = q.to_dict()
        ex = sessions.EXCHANGES.get(ins.exchange)
        d.update(instrument_id=ins.id, exchange_name=q.venue or (ex.name if ex else ins.exchange), last_update=q.as_of,
                 name=ins.name, short=ins.short, group=ins.group, kind=ins.kind, currency=ins.currency, decimals=ins.decimals,
                 exchange=ins.exchange, market={k: market.get(k) for k in ("state", "next_change", "tz", "hours", "holiday", "holidays_verified", "mode")},
                 age_seconds=(round(self.clock() - q.as_of, 1) if q.as_of else None))
        return d

    def store(self, q: Quote, ttl: float) -> None:
        self.cache.set(f"q:{q.id}", q.to_dict(), ttl)
        self.cache.set(f"last:{q.id}", q.to_dict(), LAST_GOOD_TTL)

    # ------------------------------------------------------------------ quotes
    async def quotes(self, instruments: Sequence[Instrument]) -> dict[str, tuple[Quote, Provider | None]]:
        result: dict[str, tuple[Quote, Provider | None]] = {}
        pending: list[Instrument] = []
        by_name = {p.name: p for p in self.providers}
        for ins in instruments:
            hit = self.cache.get(f"q:{ins.id}")
            src = next((p for p in self.providers if hit and p.label == hit.get("source")), None)
            if hit and src is not None and src in self.chain(ins):
                result[ins.id] = (Quote.from_dict(hit), src)
            else:
                pending.append(ins)
        # walk provider chains: each provider gets one batched call for everything still unresolved that it supports
        chains = {i.id: self.chain(i) for i in pending}
        for ins in pending:
            if not chains[ins.id]:
                result[ins.id] = (Quote(id=ins.id, status=Status.AWAITING_FEED, note=AWAITING_NOTE), None)
        unresolved = [i for i in pending if chains[i.id]]
        for p in self.providers:
            batch = [i for i in unresolved if p in chains[i.id] and i.id not in result]
            if not batch or not p.client.available():
                continue
            async with self._lock(f"p:{p.name}"):
                again = []
                for i in batch:   # single-flight: another request may have filled the cache while we waited
                    hit = self.cache.get(f"q:{i.id}")
                    if hit:
                        result[i.id] = (Quote.from_dict(hit), p)
                    else:
                        again.append(i)
                got = await p.quotes(again) if again else {}
            for qid, q in got.items():
                if q.price is None:
                    continue
                self.store(q, p.quote_ttl)
                result[qid] = (q, p)
        for ins in unresolved:
            if ins.id in result:
                continue
            last = self.cache.get(f"last:{ins.id}")
            if last and not any(p.label == last.get("source") for p in chains[ins.id]):
                last = None   # never show a value from a provider that is no longer permitted / enabled
            if last:
                q = Quote.from_dict(last)
                q.note = "Source unreachable; showing the last value received."
                if self.clock() - (q.as_of or 0) > min(p.freshness for p in chains[ins.id]):
                    q.status = Status.STALE
                result[ins.id] = (q, by_name.get(chains[ins.id][0].name))
            else:
                result[ins.id] = (Quote(id=ins.id, status=Status.OFFLINE, source=chains[ins.id][0].label,
                                        note="Feed configured but currently unreachable."), chains[ins.id][0])
        return result

    async def snapshot(self, ids: Iterable[str]) -> dict[str, Any]:
        instruments = self.resolve(ids)
        res = await self.quotes(instruments)
        mk: dict[str, dict[str, Any]] = {}
        items = []
        for ins in instruments:
            if ins.exchange not in mk:
                mk[ins.exchange] = sessions.status(ins.exchange)
            q, p = res[ins.id]
            items.append(self._decorate(ins, self._label(ins, q, p, mk[ins.exchange]), mk[ins.exchange]))
        return {"server_time": self.clock(), "items": items}

    # ------------------------------------------------------------------ bars
    async def bars(self, id_: str, tf: str, limit: int, indicators: Sequence[str] = ()) -> dict[str, Any]:
        ins = next(iter(self.resolve([id_])), None)
        if ins is None:
            raise KeyError(id_)
        if tf not in TF_SECONDS:
            raise ValueError(tf)
        key = f"b:{ins.id}:{tf}:{limit}"
        payload = self.cache.get(key)
        if payload is None:
            async with self._lock(key):
                payload = self.cache.get(key)
                if payload is None:
                    payload = await self._fetch_bars(ins, tf, limit)
                    if payload["bars"]:
                        self.cache.set(key, payload, BAR_TTL[tf])
                        self.cache.set(f"lastbars:{key}", payload, LAST_GOOD_TTL)
                    else:
                        last = self.cache.get(f"lastbars:{key}")
                        if last and payload["status"] == Status.OFFLINE.value:
                            payload = last | {"status": Status.STALE.value, "note": "Source unreachable; showing the last bars received."}
        tz = sessions.EXCHANGES[ins.exchange].tz if ins.exchange in sessions.EXCHANGES else "UTC"
        bars = [Bar(**b) for b in payload["bars"]]
        return payload | {"indicators": compute(bars, indicators, tz), "name": ins.name, "short": ins.short,
                          "decimals": ins.decimals, "market": sessions.status(ins.exchange)}

    async def _fetch_bars(self, ins: Instrument, tf: str, limit: int) -> dict[str, Any]:
        base = {"id": ins.id, "tf": tf, "bars": [], "as_of": None, "source": None, "source_url": None, "provider": None, "venue": None}
        chain = self.chain(ins)
        if not chain:
            return base | {"status": Status.AWAITING_FEED.value, "note": AWAITING_NOTE}
        capable = [p for p in chain if p.supports_tf(tf)]
        if not capable:
            return base | {"status": Status.AWAITING_FEED.value, "source": chain[0].label, "source_url": chain[0].url,
                           "note": f"The {tf} timeframe is not available from {chain[0].label}."}
        for p in capable:
            if not p.client.available():
                continue
            bars = await p.bars(ins, tf, limit)
            if bars:
                return base | {"status": p.data_status.value, "source": p.label, "source_url": p.url, "as_of": self.clock(),
                               "provider": p.name, "venue": p.venue or None, "bars": [asdict(b) for b in bars], "note": None}
        return base | {"status": Status.OFFLINE.value, "note": "Feed configured but currently unreachable.",
                       "source": capable[0].label, "source_url": capable[0].url}

    # ------------------------------------------------------------------ movers
    def _equity(self, sym: str, ex: str) -> Instrument:
        return Instrument(f"{ex}:{sym}", NAMES.get(sym, sym), sym, "india", "equity", ex, "INR",
                          {"eodhd": f"{sym}.{'NSE' if ex == 'NSE' else 'BSE'}", "twelvedata": f"{sym}:{ex}", "angelone": f"{ex}:{sym}"})

    async def movers(self, market: str, kind: str, limit: int = 10) -> dict[str, Any]:
        market = market.lower()
        if market == "crypto":
            instruments = [crypto_scanner_instrument(b) for b in CRYPTO_SCANNER]
            universe_label = f"{len(instruments)} large USD-quoted crypto pairs on Coinbase Exchange"
            exch = "CRYPTO"
        elif market in ("nse", "bse"):
            syms, universe_label = universe(market)
            instruments = [self._equity(s, market.upper()) for s in syms]
            exch = market.upper()
        else:
            raise KeyError(market)
        key = f"mv:{market}"
        rows_q = None
        cached = self.cache.get(key)
        if cached is not None:
            rows_q = [Quote.from_dict(x) for x in cached]
        else:
            if not any(self.chain(i) for i in instruments):
                return {"market": market, "kind": kind, "status": Status.AWAITING_FEED.value, "rows": [], "universe": universe_label,
                        "note": "Movers need a licensed equity feed (set EODHD_API_KEY, TWELVEDATA_API_KEY or Angel One credentials).",
                        "source": None, "as_of": None, "market_state": sessions.status(exch)}
            async with self._lock(key):
                res = await self.quotes(instruments)
                rows_q = [q for q, _ in res.values() if q.price is not None]
                if rows_q:
                    self.cache.set(key, [q.to_dict() for q in rows_q], 60)
        by_id = {i.id: i for i in instruments}

        def score(q: Quote) -> float:
            if kind == "gainers":
                return q.change_pct if q.change_pct is not None else float("-inf")
            if kind == "losers":
                return -(q.change_pct if q.change_pct is not None else float("inf"))
            if kind == "active":
                return (q.volume or 0) * (q.price or 0)
            if kind == "volume":
                return q.volume or 0
            if kind == "volatile":
                return ((q.high or 0) - (q.low or 0)) / q.prev_close if q.prev_close and q.high and q.low else 0
            raise KeyError(kind)

        ranked = sorted(rows_q or [], key=score, reverse=True)
        if kind == "gainers":
            ranked = [q for q in ranked if (q.change_pct or 0) > 0]
        if kind == "losers":
            ranked = [q for q in ranked if (q.change_pct or 0) < 0]
        rows = [{"id": q.id, "symbol": by_id[q.id].short if q.id in by_id else q.id, "name": by_id[q.id].name if q.id in by_id else q.id,
                 "price": q.price, "change": q.change, "change_pct": q.change_pct, "volume": q.volume, "market_cap": None,
                 "decimals": by_id[q.id].decimals if q.id in by_id else 2, "status": q.status.value, "as_of": q.as_of} for q in ranked[:limit]]
        src = next((q.source for q in rows_q or [] if q.source), None)
        status = rows_q[0].status.value if rows_q else Status.OFFLINE.value
        return {"market": market, "kind": kind, "status": status, "rows": rows, "universe": universe_label, "source": src,
                "as_of": max((q.fetched_at or 0 for q in rows_q or []), default=None) or None,
                "note": "Market cap is not shown: no licensed source for it is configured." if rows else
                        ("No symbols in this universe moved in this direction." if rows_q else "Feed configured but currently unreachable."),
                "change_basis": rows_q[0].change_basis if rows_q else None, "market_state": sessions.status(exch)}

    # ------------------------------------------------------------------ news & calendar
    async def news(self, tags: Sequence[str] = (), limit: int = 30) -> dict[str, Any]:
        payload = self.cache.get("news")
        if payload is None:
            async with self._lock("news"):
                payload = self.cache.get("news")
                if payload is None:
                    rss_items, report = await self.rss.fetch()
                    items = list(rss_items)
                    licensed = self.fh_news.configured()
                    if licensed:
                        items += await self.fh_news.fetch()
                    from .providers.news import dedupe
                    items = dedupe(items)
                    payload = {"items": [asdict(i) for i in items[:200]], "feeds": report, "licensed_feed": licensed,
                               "fetched_at": self.clock()}
                    if items:
                        self.cache.set("news", payload, 600)
                        self.cache.set("lastnews", payload, LAST_GOOD_TTL)
                    else:
                        payload = self.cache.get("lastnews") or payload
        items = payload["items"]
        if tags:
            want = {t.lower() for t in tags}
            items = [i for i in items if want & set(i.get("tags") or [])]
        status = "ok" if payload["items"] else "offline"
        return {"status": status, "items": items[:limit], "feeds": payload["feeds"], "licensed_feed": payload["licensed_feed"],
                "as_of": payload["fetched_at"],
                "note": None if payload["licensed_feed"] else
                "Showing official releases from publishers that permit reuse. Licensed market news appears once a news provider key is configured."}

    async def calendar(self, countries: Sequence[str] = (), importance: Sequence[str] = ()) -> dict[str, Any]:
        configured = self.calendar_src.configured()
        if not configured:
            return {"status": Status.AWAITING_FEED.value, "events": [], "source": None, "as_of": None,
                    "note": "Economic calendar needs a licensed provider (set FINNHUB_API_KEY with calendar access or FMP_API_KEY)."}
        payload = self.cache.get("cal")
        if payload is None:
            async with self._lock("cal"):
                payload = self.cache.get("cal")
                if payload is None:
                    events, src = await self.calendar_src.fetch()
                    payload = {"events": [asdict(e) for e in events], "source": src, "as_of": self.clock()}
                    if events:
                        self.cache.set("cal", payload, 900)
        ev = payload["events"]
        if countries:
            cs = {c.upper() for c in countries}
            ev = [e for e in ev if e["country"] in cs]
        if importance:
            im = {i.lower() for i in importance}
            ev = [e for e in ev if e["importance"] in im]
        return {"status": Status.DELAYED.value if payload["events"] else Status.OFFLINE.value, "events": ev,
                "source": payload["source"], "as_of": payload["as_of"], "note": None if payload["events"] else "Calendar provider unreachable."}

    # ------------------------------------------------------------------ health
    def provider_rows(self) -> list[dict[str, Any]]:
        from .policy import DEFAULTS

        rows = []
        for p in self.providers:
            perm = permission(p.name)
            d = p.describe()
            meta = DEFAULTS.get(p.name, {})
            d.update(permission=perm.to_dict(), enabled=self.policy.enabled(p.name), public=bool(p.configured() and self.policy.public_ok(p.name)),
                     requires_key=bool(meta.get("requires_key")), auth=("not_required" if not meta.get("requires_key") else
                                                                        ("configured" if p.configured() else "missing")),
                     plan=meta.get("plan"), coverage=meta.get("coverage") or [], can_enable=perm.satisfied)
            rows.append(d)
        return rows

    def health(self) -> dict[str, Any]:
        return {"cache": self.cache.backend, "providers": self.provider_rows(),
                "news": {"rss": self.rss.client.health.__dict__, "finnhub_configured": self.fh_news.configured()},
                "calendar": {"configured": self.calendar_src.configured()}}


_gateway: Gateway | None = None


def get_gateway() -> Gateway:
    global _gateway
    if _gateway is None:
        _gateway = Gateway()
    return _gateway


def set_gateway(gw: Gateway | None) -> None:
    global _gateway
    _gateway = gw
