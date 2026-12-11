"""Instrument catalogue for the public portal.

``symbols`` maps a provider name to that provider's ticker. Keyed-provider tickers follow each vendor's documented
convention but MUST be verified against your plan's symbol list; override any of them without a code change via
``MARKET_SYMBOL_OVERRIDES`` (JSON: ``{"NIFTY50": {"eodhd": "NSEI.INDX"}}``).
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Instrument:
    id: str
    name: str
    short: str
    group: str            # india | us | europe | asia | fx | crypto | commodity
    kind: str             # index | equity | fx | crypto | commodity
    exchange: str         # session id (see sessions.py)
    currency: str
    symbols: dict[str, str] = field(default_factory=dict)
    decimals: int = 2


def _i(id_: str, name: str, short: str, group: str, kind: str, exchange: str, ccy: str, decimals: int = 2,
       **symbols: str) -> Instrument:
    return Instrument(id_, name, short, group, kind, exchange, ccy, dict(symbols), decimals)


_CRYPTO = [("BTC", "Bitcoin"), ("ETH", "Ethereum"), ("SOL", "Solana"), ("XRP", "XRP")]
_KRAKEN = {"BTC": "XBTUSD", "ETH": "ETHUSD", "SOL": "SOLUSD", "XRP": "XRPUSD"}
# Venue-pinned crypto ids: "BTCUSD@COINBASE", "BTCUSD@KRAKEN" serve one exchange only (no fallback, no mixing).
VENUES = {"COINBASE": "coinbase", "KRAKEN": "kraken"}

_NSE_EQ = [("RELIANCE", "Reliance Industries"), ("HDFCBANK", "HDFC Bank"), ("ICICIBANK", "ICICI Bank"), ("INFY", "Infosys"),
           ("TCS", "Tata Consultancy Services"), ("SBIN", "State Bank of India"), ("BHARTIARTL", "Bharti Airtel"),
           ("ITC", "ITC"), ("LT", "Larsen & Toubro"), ("HINDUNILVR", "Hindustan Unilever")]
_NFO_FUT = [("NIFTY", "NIFTY 50"), ("BANKNIFTY", "NIFTY Bank"), ("FINNIFTY", "NIFTY Financial Services"),
            ("RELIANCE", "Reliance Industries"), ("HDFCBANK", "HDFC Bank")]
_MCX_MORE = [("NATURALGAS", "Natural Gas"), ("COPPER", "Copper"), ("ZINC", "Zinc"), ("ALUMINIUM", "Aluminium"),
             ("LEAD", "Lead"), ("GOLDM", "Gold Mini"), ("SILVERM", "Silver Mini"), ("CRUDEOILM", "Crude Oil Mini")]
# (ticker, name, group, exchange session id, currency, eodhd, twelvedata)
_GLOBAL_EQ = [
    ("AAPL", "Apple Inc.", "us", "NASDAQ", "USD", "AAPL.US", "AAPL"), ("MSFT", "Microsoft", "us", "NASDAQ", "USD", "MSFT.US", "MSFT"),
    ("NVDA", "NVIDIA", "us", "NASDAQ", "USD", "NVDA.US", "NVDA"), ("AMZN", "Amazon.com", "us", "NASDAQ", "USD", "AMZN.US", "AMZN"),
    ("GOOGL", "Alphabet Class A", "us", "NASDAQ", "USD", "GOOGL.US", "GOOGL"), ("JPM", "JPMorgan Chase", "us", "NYSE", "USD", "JPM.US", "JPM"),
    ("ASML", "ASML Holding", "europe", "EURONEXT", "EUR", "ASML.AS", "ASML:Euronext"),
    ("SAP", "SAP SE", "europe", "XETRA", "EUR", "SAP.XETRA", "SAP:XETR"), ("SHEL", "Shell plc", "europe", "LSE", "GBP", "SHEL.LSE", "SHEL:LSE"),
    ("MC", "LVMH", "europe", "EURONEXT", "EUR", "MC.PA", "MC:Euronext"),
    ("7203", "Toyota Motor", "asia", "TSE", "JPY", "7203.TSE", "7203:JPX"), ("9984", "SoftBank Group", "asia", "TSE", "JPY", "9984.TSE", "9984:JPX"),
    ("0700", "Tencent Holdings", "asia", "HKEX", "HKD", "0700.HK", "0700:HKEX"), ("005930", "Samsung Electronics", "asia", "KRX", "KRW", "005930.KO", "005930:KRX"),
]
_GLOBAL_CMD = [
    ("XAUUSD", "Gold spot / US Dollar", "GOLD", "XAUUSD.FOREX", "XAU/USD"), ("XAGUSD", "Silver spot / US Dollar", "SILVER", "XAGUSD.FOREX", "XAG/USD"),
    ("WTI", "WTI Crude Oil", "WTI CRUDE", "CL.COMM", "WTI/USD"), ("BRENT", "Brent Crude Oil", "BRENT", "BZ.COMM", "BRENT/USD"),
    ("NATGAS", "Natural Gas (Henry Hub)", "NAT GAS", "NG.COMM", "NG/USD"), ("COPPER", "Copper", "COPPER", "HG.COMM", "XCU/USD"),
]
# (id, name, short, quote ccy, decimals, frankfurter pair)
_FX_MORE = [
    ("USDCHF", "US Dollar / Swiss Franc", "USD/CHF", "CHF", 4, "USD/CHF"), ("USDCAD", "US Dollar / Canadian Dollar", "USD/CAD", "CAD", 4, "USD/CAD"),
    ("NZDUSD", "New Zealand Dollar / US Dollar", "NZD/USD", "USD", 4, "NZD/USD"), ("EURGBP", "Euro / British Pound", "EUR/GBP", "GBP", 4, "EUR/GBP"),
    ("EURJPY", "Euro / Japanese Yen", "EUR/JPY", "JPY", 3, "EUR/JPY"), ("EURINR", "Euro / Indian Rupee", "EUR/INR", "INR", 4, "EUR/INR"),
    ("GBPINR", "British Pound / Indian Rupee", "GBP/INR", "INR", 4, "GBP/INR"),
]

INSTRUMENTS: list[Instrument] = [
    # ---- India (indices need a licensed feed) ----
    _i("NIFTY50", "NIFTY 50", "NIFTY 50", "india", "index", "NSE", "INR", angelone="NSE:Nifty 50", eodhd="NSEI.INDX",
       twelvedata="NIFTY 50:NSE", finnhub="^NSEI"),
    _i("BANKNIFTY", "NIFTY Bank", "BANK NIFTY", "india", "index", "NSE", "INR", angelone="NSE:Nifty Bank",
       eodhd="NSEBANK.INDX", twelvedata="NIFTY BANK:NSE", finnhub="^NSEBANK"),
    _i("SENSEX", "S&P BSE SENSEX", "SENSEX", "india", "index", "BSE", "INR", angelone="BSE:SENSEX", eodhd="BSESN.INDX",
       twelvedata="SENSEX:BSE", finnhub="^BSESN"),
    _i("NIFTYIT", "NIFTY IT", "NIFTY IT", "india", "index", "NSE", "INR", angelone="NSE:Nifty IT", eodhd="CNXIT.INDX",
       twelvedata="NIFTY IT:NSE"),
    _i("NIFTYFIN", "NIFTY Financial Services", "FINNIFTY", "india", "index", "NSE", "INR",
       angelone="NSE:Nifty Fin Service", eodhd="CNXFIN.INDX", twelvedata="NIFTY FIN SERVICE:NSE"),
    _i("NIFTYMIDCAP", "NIFTY Midcap 100", "NIFTY MIDCAP", "india", "index", "NSE", "INR", angelone="NSE:NIFTY MIDCAP 100",
       eodhd="CNXMIDCAP.INDX", twelvedata="NIFTY MIDCAP 100:NSE"),
    *[_i(f"NSE:{s}", n, s, "india", "equity", "NSE", "INR", eodhd=f"{s}.NSE", twelvedata=f"{s}:NSE", angelone=f"NSE:{s}")
      for s, n in _NSE_EQ],
    *[_i(f"BSE:{s}", n, f"{s} (BSE)", "india", "equity", "BSE", "INR", eodhd=f"{s}.BSE", angelone=f"BSE:{s}")
      for s, n in _NSE_EQ[:5]],
    *[_i(f"NFO:{u}-FUT", f"{n} Futures (near month)", f"{u} FUT", "india", "future", "NFO", "INR", angelone=f"NFO:{u}-FUT")
      for u, n in _NFO_FUT],
    *[_i(f"NFO:{u}-OPT", f"{n} Options chain", f"{u} OPT", "india", "option", "NFO", "INR", angelone=f"NFO:{u}-OPT")
      for u, n in _NFO_FUT[:3]],
    _i("USDINR", "US Dollar / Indian Rupee", "USD/INR", "fx", "fx", "FX", "INR", 4, frankfurter="USD/INR",
       twelvedata="USD/INR", eodhd="USDINR.FOREX"),
    _i("MCXGOLD", "MCX Gold (near month)", "MCX GOLD", "commodity", "commodity", "MCX", "INR", angelone="MCX:GOLD"),
    _i("MCXSILVER", "MCX Silver (near month)", "MCX SILVER", "commodity", "commodity", "MCX", "INR", angelone="MCX:SILVER"),
    _i("MCXCRUDE", "MCX Crude Oil (near month)", "CRUDE OIL", "commodity", "commodity", "MCX", "INR",
       angelone="MCX:CRUDEOIL"),
    *[_i(f"MCX{c}", f"MCX {n} (near month)", f"MCX {n.upper()}", "commodity", "commodity", "MCX", "INR", angelone=f"MCX:{c}")
      for c, n in _MCX_MORE],
    # ---- United States ----
    _i("SPX", "S&P 500", "S&P 500", "us", "index", "NYSE", "USD", eodhd="GSPC.INDX", twelvedata="SPX", finnhub="^GSPC"),
    _i("NDX", "NASDAQ Composite", "NASDAQ", "us", "index", "NASDAQ", "USD", eodhd="IXIC.INDX", twelvedata="IXIC",
       finnhub="^IXIC"),
    _i("DJI", "Dow Jones Industrial Average", "DOW JONES", "us", "index", "NYSE", "USD", eodhd="DJI.INDX",
       twelvedata="DJI", finnhub="^DJI"),
    _i("NYA", "NYSE Composite", "NYSE", "us", "index", "NYSE", "USD", eodhd="NYA.INDX", twelvedata="NYA"),
    # ---- Europe ----
    _i("FTSE", "FTSE 100", "FTSE 100", "europe", "index", "LSE", "GBP", eodhd="FTSE.INDX", twelvedata="FTSE"),
    _i("DAX", "DAX 40", "DAX", "europe", "index", "XETRA", "EUR", eodhd="GDAXI.INDX", twelvedata="DAX"),
    _i("CAC", "CAC 40", "CAC 40", "europe", "index", "EURONEXT", "EUR", eodhd="FCHI.INDX", twelvedata="FCHI"),
    _i("STOXX600", "STOXX Europe 600", "STOXX 600", "europe", "index", "XETRA", "EUR", eodhd="STOXX.INDX",
       twelvedata="STOXX"),
    # ---- Asia ----
    _i("N225", "Nikkei 225", "NIKKEI 225", "asia", "index", "TSE", "JPY", eodhd="N225.INDX", twelvedata="N225"),
    _i("HSI", "Hang Seng Index", "HANG SENG", "asia", "index", "HKEX", "HKD", eodhd="HSI.INDX", twelvedata="HSI"),
    _i("SSEC", "Shanghai Composite", "SHANGHAI", "asia", "index", "SSE", "CNY", eodhd="000001.SHG", twelvedata="000001:SSE"),
    _i("KOSPI", "KOSPI", "KOSPI", "asia", "index", "KRX", "KRW", eodhd="KS11.INDX", twelvedata="KS11"),
    # ---- Global stocks (need a permitted licensed feed) ----
    *[_i(f"{ex}:{t}", n, t, g, "equity", ex, ccy, eodhd=e, twelvedata=td) for t, n, g, ex, ccy, e, td in _GLOBAL_EQ],
    # ---- Global commodities (need a permitted licensed feed) ----
    *[_i(i, n, sh, "commodity", "commodity", "GLOBAL", "USD", 2, eodhd=e, twelvedata=td) for i, n, sh, e, td in _GLOBAL_CMD],
    # ---- FX (ECB reference rates, daily, via Frankfurter; keyed providers upgrade to intraday) ----
    _i("EURUSD", "Euro / US Dollar", "EUR/USD", "fx", "fx", "FX", "USD", 4, frankfurter="EUR/USD",
       twelvedata="EUR/USD", eodhd="EURUSD.FOREX"),
    _i("GBPUSD", "British Pound / US Dollar", "GBP/USD", "fx", "fx", "FX", "USD", 4, frankfurter="GBP/USD",
       twelvedata="GBP/USD", eodhd="GBPUSD.FOREX"),
    _i("USDJPY", "US Dollar / Japanese Yen", "USD/JPY", "fx", "fx", "FX", "JPY", 3, frankfurter="USD/JPY",
       twelvedata="USD/JPY", eodhd="USDJPY.FOREX"),
    _i("AUDUSD", "Australian Dollar / US Dollar", "AUD/USD", "fx", "fx", "FX", "USD", 4, frankfurter="AUD/USD",
       twelvedata="AUD/USD", eodhd="AUDUSD.FOREX"),
    *[_i(i, n, sh, "fx", "fx", "FX", q, d, frankfurter=fr, twelvedata=fr, eodhd=f"{i}.FOREX") for i, n, sh, q, d, fr in _FX_MORE],
    # ---- Crypto (public exchange market data, real-time) ----
    *[_i(f"{c}USD", f"{n} / US Dollar", f"{c}/USD", "crypto", "crypto", "CRYPTO", "USD", 4 if c == "XRP" else 2,
         coinbase=f"{c}-USD", kraken=_KRAKEN[c], kraken_ws=f"{c}/USD") for c, n in _CRYPTO],
]

# Extra crypto pairs used only by the crypto movers scanner (Coinbase USD products).
CRYPTO_SCANNER = ["BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "AVAX", "LINK", "DOT", "LTC", "BCH", "UNI", "ATOM",
                  "XLM", "AAVE", "NEAR", "FIL", "ETC", "ALGO", "SHIB"]

TICKER_IDS = ["NIFTY50", "BANKNIFTY", "SENSEX", "NIFTYIT", "NIFTYFIN", "NIFTYMIDCAP", "USDINR", "MCXGOLD", "MCXSILVER", "MCXCRUDE",
              "SPX", "NDX", "DJI", "FTSE", "DAX", "N225", "HSI", "BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD"]

OVERVIEW = {
    "india": ["NIFTY50", "SENSEX", "BANKNIFTY", "NIFTYFIN", "NIFTYIT", "NIFTYMIDCAP", "MCXGOLD", "MCXSILVER", "MCXCRUDE"],
    "us": ["NYA", "NDX", "SPX", "DJI"],
    "europe": ["FTSE", "DAX", "CAC", "STOXX600"],
    "asia": ["N225", "HSI", "SSEC", "KOSPI"],
    "fx": ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDINR"],
    "crypto": ["BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD"],
}


def _apply_overrides(items: list[Instrument]) -> dict[str, Instrument]:
    raw = os.environ.get("MARKET_SYMBOL_OVERRIDES", "").strip()
    over: dict[str, dict[str, str]] = {}
    if raw:
        try:
            over = json.loads(raw)
        except ValueError:
            over = {}
    out: dict[str, Instrument] = {}
    for ins in items:
        if ins.id in over and isinstance(over[ins.id], dict):
            syms = {**ins.symbols, **{k: str(v) for k, v in over[ins.id].items()}}
            ins = Instrument(ins.id, ins.name, ins.short, ins.group, ins.kind, ins.exchange, ins.currency, syms, ins.decimals)
        out[ins.id] = ins
    return out


def catalog() -> dict[str, Instrument]:
    return _apply_overrides(INSTRUMENTS)


def venue_instrument(ins: Instrument, venue: str) -> Instrument | None:
    """The same instrument restricted to one exchange, with an id that says so (``BTCUSD@KRAKEN``)."""
    prov = VENUES.get(venue.upper())
    if prov is None or prov not in ins.symbols:
        return None
    syms = {k: v for k, v in ins.symbols.items() if k == prov or k == f"{prov}_ws"}
    label = "Coinbase Exchange" if prov == "coinbase" else "Kraken"
    return Instrument(f"{ins.id}@{venue.upper()}", f"{ins.name} · {label}", f"{ins.short} · {label}", ins.group, ins.kind,
                      ins.exchange, ins.currency, syms, ins.decimals)


def crypto_scanner_instrument(base: str) -> Instrument:
    return Instrument(f"{base}USD", f"{base} / US Dollar", f"{base}/USD", "crypto", "crypto", "CRYPTO", "USD",
                      {"coinbase": f"{base}-USD"}, 6 if base in ("SHIB",) else 4)
