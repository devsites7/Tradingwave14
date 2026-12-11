"""Exchange sessions and holiday calendars.

Regular hours are the exchanges' published core sessions. Holiday lists are loaded ONLY where they were taken from the
exchange's own publication; for every other exchange ``holidays_verified`` is False and the UI says so instead of
guessing. Add a year by appending to ``HOLIDAYS`` with its source.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

UTC = ZoneInfo("UTC")


@dataclass(frozen=True)
class Exchange:
    id: str
    name: str
    tz: str
    sessions: tuple[tuple[str, str], ...]        # local HH:MM open/close pairs (a gap between pairs is a lunch break)
    region: str
    weekdays: tuple[int, ...] = (0, 1, 2, 3, 4)
    pre_open: tuple[str, str] | None = None
    always_open: bool = False
    mode: str = "regular"                         # regular | 24x7 | 24x5
    notes: str = ""
    holidays_source: str | None = None
    holiday_years: tuple[int, ...] = field(default_factory=tuple)


# Official holiday lists (date -> name). Weekend holidays are omitted (no session to close).
_NSE_2026 = {  # NSE circular NSE/CMTR/71775 (12 Dec 2025) + addendum NSE/CMTR/72260 (12 Jan 2026); nse.in holidays page
    "2026-01-15": "Municipal Corporation Election - Maharashtra", "2026-01-26": "Republic Day", "2026-03-03": "Holi",
    "2026-03-26": "Shri Ram Navami", "2026-03-31": "Shri Mahavir Jayanti", "2026-04-03": "Good Friday",
    "2026-04-14": "Dr. Baba Saheb Ambedkar Jayanti", "2026-05-01": "Maharashtra Day", "2026-05-28": "Bakri Id",
    "2026-06-26": "Muharram", "2026-09-14": "Ganesh Chaturthi", "2026-10-02": "Mahatma Gandhi Jayanti",
    "2026-10-20": "Dussehra", "2026-11-10": "Diwali-Balipratipada", "2026-11-24": "Prakash Gurpurb Sri Guru Nanak Dev",
    "2026-12-25": "Christmas",
}
_NYSE = {  # nyse.com/markets/hours-calendars (2026, 2027)
    "2026-01-01": "New Year's Day", "2026-01-19": "Martin Luther King, Jr. Day", "2026-02-16": "Washington's Birthday",
    "2026-04-03": "Good Friday", "2026-05-25": "Memorial Day", "2026-06-19": "Juneteenth", "2026-07-03": "Independence Day (observed)",
    "2026-09-07": "Labor Day", "2026-11-26": "Thanksgiving Day", "2026-12-25": "Christmas Day",
    "2027-01-01": "New Year's Day", "2027-01-18": "Martin Luther King, Jr. Day", "2027-02-15": "Washington's Birthday",
    "2027-03-26": "Good Friday", "2027-05-31": "Memorial Day", "2027-06-18": "Juneteenth (observed)",
    "2027-07-05": "Independence Day (observed)", "2027-09-06": "Labor Day", "2027-11-25": "Thanksgiving Day",
    "2027-12-24": "Christmas Day (observed)",
}
_NYSE_EARLY = {"2026-11-27": "13:00", "2026-12-24": "13:00", "2027-11-26": "13:00"}

HOLIDAYS: dict[str, dict[str, str]] = {"NSE": _NSE_2026, "BSE": _NSE_2026, "NYSE": _NYSE, "NASDAQ": _NYSE}
EARLY_CLOSE: dict[str, dict[str, str]] = {"NYSE": _NYSE_EARLY, "NASDAQ": _NYSE_EARLY}

EXCHANGES: dict[str, Exchange] = {e.id: e for e in [
    Exchange("NSE", "National Stock Exchange of India", "Asia/Kolkata", (("09:15", "15:30"),), "india", pre_open=("09:00", "09:08"),
             holidays_source="NSE circular NSE/CMTR/71775 + addendum NSE/CMTR/72260 (2026). 2027 list not yet published by NSE.",
             holiday_years=(2026,)),
    Exchange("BSE", "BSE Ltd", "Asia/Kolkata", (("09:15", "15:30"),), "india", pre_open=("09:00", "09:08"),
             holidays_source="Equity trading holidays common with NSE for 2026 (NSE/CMTR/71775); confirm on bseindia.com.",
             holiday_years=(2026,)),
    Exchange("NFO", "NSE Futures & Options", "Asia/Kolkata", (("09:15", "15:30"),), "india",
             holidays_source="Same equity-derivatives holiday list as NSE cash for 2026.", holiday_years=(2026,)),
    Exchange("MCX", "Multi Commodity Exchange of India", "Asia/Kolkata", (("09:00", "23:30"),), "india",
             notes="Evening session ends 23:30 IST while the US observes daylight saving time and 23:55 IST otherwise. "
                   "Exchange holidays not loaded: MCX publishes its own (often evening-only) holiday calendar."),
    Exchange("NYSE", "New York Stock Exchange", "America/New_York", (("09:30", "16:00"),), "us",
             holidays_source="nyse.com holidays & trading hours (2026-2027)", holiday_years=(2026, 2027)),
    Exchange("NASDAQ", "Nasdaq", "America/New_York", (("09:30", "16:00"),), "us",
             holidays_source="US market holidays as published by NYSE (Nasdaq observes the same days)", holiday_years=(2026, 2027)),
    Exchange("LSE", "London Stock Exchange", "Europe/London", (("08:00", "16:30"),), "europe"),
    Exchange("XETRA", "Xetra (Deutsche Börse)", "Europe/Berlin", (("09:00", "17:30"),), "europe"),
    Exchange("EURONEXT", "Euronext Paris", "Europe/Paris", (("09:00", "17:30"),), "europe"),
    Exchange("TSE", "Tokyo Stock Exchange", "Asia/Tokyo", (("09:00", "11:30"), ("12:30", "15:30")), "asia"),
    Exchange("HKEX", "Hong Kong Exchanges", "Asia/Hong_Kong", (("09:30", "12:00"), ("13:00", "16:00")), "asia"),
    Exchange("SSE", "Shanghai Stock Exchange", "Asia/Shanghai", (("09:30", "11:30"), ("13:00", "15:00")), "asia"),
    Exchange("KRX", "Korea Exchange", "Asia/Seoul", (("09:00", "15:30"),), "asia"),
    Exchange("CRYPTO", "Crypto (24×7)", "UTC", (), "crypto", always_open=True, mode="24x7",
             notes="Spot crypto trades continuously; change is measured over a rolling 24 hours."),
    Exchange("FX", "Foreign exchange (24×5)", "America/New_York", (), "fx", mode="24x5",
             notes="Spot FX trades from Sunday 17:00 to Friday 17:00 New York time. ECB reference rates are fixed once per "
                   "TARGET business day around 16:00 CET."),
    Exchange("GLOBAL", "Global commodities (OTC spot / futures, ~24×5)", "America/New_York", (), "commodity", mode="24x5",
             notes="Spot metals and energy futures trade almost continuously Sunday evening to Friday evening New York time, "
                   "with a daily maintenance break that is not modelled here."),
]}


def _hm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def _us_dst(d: date) -> bool:
    noon = datetime.combine(d, time(12), ZoneInfo("America/New_York"))
    return bool(noon.dst())


def _sessions_for(ex: Exchange, d: date) -> list[tuple[time, time]]:
    sess = [(_hm(a), _hm(b)) for a, b in ex.sessions]
    if ex.id == "MCX":
        sess = [(_hm("09:00"), _hm("23:30" if _us_dst(d) else "23:55"))]
    early = EARLY_CLOSE.get(ex.id, {}).get(d.isoformat())
    if early:
        sess = [(a, min(b, _hm(early))) for a, b in sess]
    return sess


def holiday(ex: Exchange, d: date) -> str | None:
    return HOLIDAYS.get(ex.id, {}).get(d.isoformat())


def holidays_verified(ex: Exchange, d: date) -> bool:
    return ex.always_open or ex.mode == "24x5" or d.year in ex.holiday_years


def is_trading_day(ex: Exchange, d: date) -> bool:
    return d.weekday() in ex.weekdays and holiday(ex, d) is None


def status(ex_id: str, now: datetime | None = None) -> dict[str, Any]:
    ex = EXCHANGES[ex_id]
    now = (now or datetime.now(UTC)).astimezone(UTC)
    tz = ZoneInfo(ex.tz)
    local = now.astimezone(tz)
    base: dict[str, Any] = {
        "id": ex.id, "name": ex.name, "tz": ex.tz, "region": ex.region, "mode": ex.mode,
        "local_time": local.isoformat(timespec="minutes"),
        "hours": " · ".join(f"{a}–{b}" for a, b in ex.sessions) if ex.sessions else ("24×7" if ex.always_open else "Sun 17:00 – Fri 17:00"),
        "notes": ex.notes or None,
        "holidays_verified": holidays_verified(ex, local.date()),
        "holidays_source": ex.holidays_source,
        "holiday": None,
    }
    if ex.always_open:
        return base | {"state": "open", "next_change": None}
    if ex.mode == "24x5":
        wd, t = local.weekday(), local.time()
        closed = wd == 5 or (wd == 4 and t >= time(17)) or (wd == 6 and t < time(17))
        if closed:
            days = (6 - wd) % 7
            reopen = datetime.combine(local.date() + timedelta(days=days), time(17), tz)
            return base | {"state": "weekend", "next_change": reopen.timestamp()}
        days = (4 - wd) % 7
        close = datetime.combine(local.date() + timedelta(days=days), time(17), tz)
        return base | {"state": "open", "next_change": close.timestamp()}

    d = local.date()
    hol = holiday(ex, d)
    if hol:
        base["holiday"] = hol
    if is_trading_day(ex, d):
        sess = _sessions_for(ex, d)
        t = local.time()
        for i, (a, b) in enumerate(sess):
            if a <= t < b:
                return base | {"state": "open", "next_change": datetime.combine(d, b, tz).timestamp()}
            if t < a:
                if i == 0 and ex.pre_open and _hm(ex.pre_open[0]) <= t < _hm(ex.pre_open[1]):
                    state = "pre_open"
                else:
                    state = "break" if i > 0 else "pre_market"
                return base | {"state": state, "next_change": datetime.combine(d, a, tz).timestamp()}
    # closed for the day: find the next session start (looking ahead at most 10 days)
    nd = d + timedelta(days=1)
    for _ in range(10):
        if is_trading_day(ex, nd):
            start = _sessions_for(ex, nd)[0][0]
            state = "holiday" if hol else ("weekend" if d.weekday() not in ex.weekdays else "closed")
            return base | {"state": state, "next_change": datetime.combine(nd, start, tz).timestamp()}
        nd += timedelta(days=1)
    return base | {"state": "closed", "next_change": None}


def all_status(now: datetime | None = None) -> list[dict[str, Any]]:
    return [status(k, now) for k in EXCHANGES]
