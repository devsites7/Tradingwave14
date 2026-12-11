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
    _i("NIFTYFIN", "NIFTY Financial Services", "NIFTY FIN", "india", "index", "NSE", "INR",
       angelone="NSE:Nifty Fin Service", eodhd="CNXFIN.INDX", twelvedata="NIFTY FIN SERVICE:NSE"),
    _i("USDINR", "US Dollar / Indian Rupee", "USD/INR", "fx", "fx", "FX", "INR", 4, frankfurter="USD/INR",
       twelvedata="USD/INR", eodhd="USDINR.FOREX"),
    _i("MCXGOLD", "MCX Gold (near month)", "MCX GOLD", "commodity", "commodity", "MCX", "INR", angelone="MCX:GOLD"),
    _i("MCXSILVER", "MCX Silver (near month)", "MCX SILVER", "commodity", "commodity", "MCX", "INR", angelone="MCX:SILVER"),
    _i("MCXCRUDE", "MCX Crude Oil (near month)", "CRUDE OIL", "commodity", "commodity", "MCX", "INR",
       angelone="MCX:CRUDEOIL"),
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
    # ---- FX (ECB reference rates, daily, via Frankfurter; keyed providers upgrade to intraday) ----
    _i("EURUSD", "Euro / US Dollar", "EUR/USD", "fx", "fx", "FX", "USD", 4, frankfurter="EUR/USD",
       twelvedata="EUR/USD", eodhd="EURUSD.FOREX"),
    _i("GBPUSD", "British Pound / US Dollar", "GBP/USD", "fx", "fx", "FX", "USD", 4, frankfurter="GBP/USD",
       twelvedata="GBP/USD", eodhd="GBPUSD.FOREX"),
    _i("USDJPY", "US Dollar / Japanese Yen", "USD/JPY", "fx", "fx", "FX", "JPY", 3, frankfurter="USD/JPY",
       twelvedata="USD/JPY", eodhd="USDJPY.FOREX"),
    _i("AUDUSD", "Australian Dollar / US Dollar", "AUD/USD", "fx", "fx", "FX", "USD", 4, frankfurter="AUD/USD",
       twelvedata="AUD/USD", eodhd="AUDUSD.FOREX"),
    # ---- Crypto (public exchange market data, real-time) ----
    *[_i(f"{c}USD", f"{n} / US Dollar", f"{c}/USD", "crypto", "crypto", "CRYPTO", "USD", 4 if c == "XRP" else 2,
         coinbase=f"{c}-USD", kraken=_KRAKEN[c]) for c, n in _CRYPTO],
]

# Extra crypto pairs used only by the crypto movers scanner (Coinbase USD products).
CRYPTO_SCANNER = ["BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "AVAX", "LINK", "DOT", "LTC", "BCH", "UNI", "ATOM",
                  "XLM", "AAVE", "NEAR", "FIL", "ETC", "ALGO", "SHIB"]

TICKER_IDS = ["NIFTY50", "BANKNIFTY", "SENSEX", "NIFTYIT", "NIFTYFIN", "USDINR", "MCXGOLD", "MCXSILVER", "MCXCRUDE",
              "SPX", "NDX", "DJI", "FTSE", "DAX", "N225", "HSI", "BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD"]

OVERVIEW = {
    "india": ["NIFTY50", "SENSEX", "BANKNIFTY", "MCXGOLD"],
    "us": ["NYA", "NDX", "SPX", "DJI"],
    "europe": ["FTSE", "DAX", "CAC", "STOXX600"],
    "asia": ["N225", "HSI", "SSEC", "KOSPI"],
    "fx": ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD"],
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


def crypto_scanner_instrument(base: str) -> Instrument:
    return Instrument(f"{base}USD", f"{base} / US Dollar", f"{base}/USD", "crypto", "crypto", "CRYPTO", "USD",
                      {"coinbase": f"{base}-USD"}, 6 if base in ("SHIB",) else 4)
