"""News and economic-calendar sources.

Free tier: official RSS feeds whose publishers permit reuse with attribution. Only title, link, publisher and time are
used (no article bodies, no images). Feeds were checked on 2026-12-11:

* Federal Reserve Board - public domain, "cite the Board as the source" (federalreserve.gov/disclaimer.htm).
* European Central Bank - "free use ... ECB must be cited as the source" (ecb.europa.eu/services/disclaimer).
* U.S. SEC - U.S. government work; automated access must declare a User-Agent and stay under 10 requests/second.

Omitted by default: RBI (deep links to internal pages need prior written permission), Bank of England (non-commercial
reuse only), SEBI and commercial publishers (no explicit reuse permission found). Add a feed through ``NEWS_RSS_EXTRA``
only after its publisher's permission is on file.

Licensed: Finnhub market news (``FINNHUB_API_KEY``); economic calendar from Finnhub or Financial Modeling Prep (``FMP_API_KEY``).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Any

from ..http import ProviderClient, UpstreamError
from ..models import CalendarEvent, NewsItem


@dataclass(frozen=True)
class Feed:
    id: str
    publisher: str
    url: str
    region: str
    tags: tuple[str, ...]
    terms: str


DEFAULT_FEEDS = [
    Feed("fed", "Federal Reserve Board", "https://www.federalreserve.gov/feeds/press_all.xml", "us",
         ("economy", "global", "central-banks"), "Public domain; cite the Federal Reserve Board as source."),
    Feed("ecb", "European Central Bank", "https://www.ecb.europa.eu/rss/press.html", "europe",
         ("economy", "global", "central-banks"), "Free use with the ECB cited as source."),
    Feed("sec", "U.S. Securities and Exchange Commission", "https://www.sec.gov/news/pressreleases.rss", "us",
         ("stocks", "corporate", "global", "regulators"), "U.S. government work; fair-access policy observed."),
]


def feeds() -> list[Feed]:
    out = list(DEFAULT_FEEDS)
    raw = os.environ.get("NEWS_RSS_EXTRA", "").strip()   # JSON list of {id,publisher,url,region,tags,terms}
    if raw:
        try:
            for d in json.loads(raw):
                out.append(Feed(d["id"], d["publisher"], d["url"], d.get("region", "global"), tuple(d.get("tags", [])),
                                d.get("terms", "Permission on file")))
        except (ValueError, KeyError, TypeError):
            pass
    return out


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def _parse_time(s: str | None) -> float | None:
    if not s:
        return None
    s = s.strip()
    try:
        dt = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.timestamp()


def parse_rss(xml: str, feed: Feed, limit: int = 25) -> list[NewsItem]:
    try:
        root = ET.fromstring(xml.lstrip("\ufeff").strip())
    except ET.ParseError:
        return []
    items: list[NewsItem] = []
    ns_atom = "{http://www.w3.org/2005/Atom}"
    nodes = root.findall(".//item") or root.findall(f".//{ns_atom}entry")
    for it in nodes[:limit]:
        title = (it.findtext("title") or it.findtext(f"{ns_atom}title") or "").strip()
        link = (it.findtext("link") or "").strip()
        if not link:
            el = it.find(f"{ns_atom}link")
            link = el.get("href", "") if el is not None else ""
        ts = _parse_time(it.findtext("pubDate") or it.findtext("{http://purl.org/dc/elements/1.1/}date")
                         or it.findtext(f"{ns_atom}updated"))
        if not title or not link.startswith("http") or ts is None:
            continue
        items.append(NewsItem(id=hashlib.sha1(link.encode()).hexdigest()[:16], title=re.sub(r"\s+", " ", title)[:300], url=link,
                              source=feed.publisher, published_at=ts, category=feed.tags[0] if feed.tags else "global",
                              region=feed.region, tags=list(feed.tags), provider=f"rss:{feed.id}"))
    return items


def dedupe(items: list[NewsItem]) -> list[NewsItem]:
    seen: set[str] = set()
    out: list[NewsItem] = []
    for n in sorted(items, key=lambda x: -x.published_at):
        k = _norm(n.title)[:120]
        if k in seen or n.url in seen:
            continue
        seen.update({k, n.url})
        out.append(n)
    return out


class RssNews:
    name = "rss"

    def __init__(self, client: ProviderClient | None = None) -> None:
        self.client = client or ProviderClient("rss", min_interval=0.2)

    async def fetch(self) -> tuple[list[NewsItem], list[dict[str, Any]]]:
        items: list[NewsItem] = []
        report: list[dict[str, Any]] = []
        for fd in feeds():
            try:
                xml = await self.client.get(fd.url, expect="text", headers={"Accept": "application/rss+xml, application/xml, text/xml"})
                got = parse_rss(xml, fd)
                items += got
                report.append({"id": fd.id, "publisher": fd.publisher, "ok": True, "items": len(got), "terms": fd.terms})
            except UpstreamError as exc:
                report.append({"id": fd.id, "publisher": fd.publisher, "ok": False, "error": str(exc)[:120], "terms": fd.terms})
            # a single failing feed must not put the others into backoff
            self.client.health.backoff_until = None
        return dedupe(items), report


_FH_TAGS = {"general": ["global", "stocks"], "forex": ["forex", "global"], "crypto": ["crypto"], "merger": ["corporate", "stocks"]}


class FinnhubNews:
    name = "finnhub-news"

    def __init__(self, client: ProviderClient | None = None) -> None:
        self.client = client or ProviderClient("finnhub-news", min_interval=1.05)

    @staticmethod
    def configured() -> bool:
        return bool(os.environ.get("FINNHUB_API_KEY", "").strip())

    async def fetch(self) -> list[NewsItem]:
        out: list[NewsItem] = []
        for cat, tags in _FH_TAGS.items():
            try:
                rows = await self.client.get("https://finnhub.io/api/v1/news", params={"category": cat, "token": os.environ["FINNHUB_API_KEY"]})
            except UpstreamError:
                continue
            for r in rows if isinstance(rows, list) else []:
                if not r.get("headline") or not str(r.get("url", "")).startswith("http"):
                    continue
                out.append(NewsItem(id=f"fh{r.get('id')}", title=r["headline"][:300], url=r["url"], source=r.get("source") or "Finnhub",
                                    published_at=float(r.get("datetime") or 0), category=tags[0], region="global", tags=tags,
                                    summary=(r.get("summary") or None) and r["summary"][:400], image=r.get("image") or None,
                                    provider="finnhub"))
        return out


def _imp(v: Any) -> str:
    s = str(v or "").lower()
    if s in ("3", "high"):
        return "high"
    if s in ("2", "medium"):
        return "medium"
    return "low"


def _s(v: Any) -> str | None:
    return None if v is None or v == "" else str(v)


class CalendarSource:
    """Economic calendar: Finnhub (``FINNHUB_API_KEY``, plan must include it) then FMP (``FMP_API_KEY``)."""

    def __init__(self, client: ProviderClient | None = None) -> None:
        self.client = client or ProviderClient("calendar", min_interval=1.0)

    @staticmethod
    def configured() -> list[str]:
        return [n for n, k in (("finnhub", "FINNHUB_API_KEY"), ("fmp", "FMP_API_KEY")) if os.environ.get(k, "").strip()]

    async def fetch(self, days_back: int = 2, days_ahead: int = 10) -> tuple[list[CalendarEvent], str | None]:
        start = (datetime.now(UTC) - timedelta(days=days_back)).date().isoformat()
        end = (datetime.now(UTC) + timedelta(days=days_ahead)).date().isoformat()
        for name in self.configured():
            try:
                if name == "finnhub":
                    d = await self.client.get("https://finnhub.io/api/v1/calendar/economic",
                                              params={"from": start, "to": end, "token": os.environ["FINNHUB_API_KEY"]})
                    rows = (d or {}).get("economicCalendar") or []
                    ev = [CalendarEvent(id=hashlib.sha1(f"{r.get('time')}{r.get('country')}{r.get('event')}".encode()).hexdigest()[:16],
                                        title=r["event"], country=str(r.get("country") or "").upper(),
                                        time=_parse_time(str(r["time"]).replace(" ", "T") + "+00:00") or 0, importance=_imp(r.get("impact")),
                                        actual=_s(r.get("actual")), forecast=_s(r.get("estimate")), previous=_s(r.get("prev")),
                                        unit=_s(r.get("unit")), provider="Finnhub") for r in rows if r.get("event") and r.get("time")]
                else:
                    rows = await self.client.get("https://financialmodelingprep.com/stable/economic-calendar",
                                                 params={"from": start, "to": end, "apikey": os.environ["FMP_API_KEY"]})
                    ev = [CalendarEvent(id=hashlib.sha1(f"{r.get('date')}{r.get('country')}{r.get('event')}".encode()).hexdigest()[:16],
                                        title=r["event"], country=str(r.get("country") or "").upper(),
                                        time=_parse_time(str(r["date"]).replace(" ", "T") + "+00:00") or 0, importance=_imp(r.get("impact")),
                                        actual=_s(r.get("actual")), forecast=_s(r.get("estimate")), previous=_s(r.get("previous")),
                                        unit=_s(r.get("unit")), provider="Financial Modeling Prep") for r in rows if r.get("event") and r.get("date")]
            except (UpstreamError, KeyError, TypeError, AttributeError):
                continue
            if ev:
                return sorted(ev, key=lambda e: e.time), ("Finnhub" if name == "finnhub" else "Financial Modeling Prep")
        return [], None
