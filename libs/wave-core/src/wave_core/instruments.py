"""Static instrument master (Phase-1 seed).

This is a *seed* list so the product works end-to-end before the licensed
point-in-time instrument master (Phase 2) is loaded. Lot sizes and tick sizes
are illustrative and MUST be verified against the exchange contract master
before any real use; F&O lot sizes change periodically.

Crypto instruments (segment ``CRYPTO``) are *venue-pinned*: ``COINBASE:BTCUSD``
only ever uses Coinbase Exchange candles and ``KRAKEN:BTCUSD`` only Kraken's, so
one backtest series never mixes prices from two exchanges. They trade 24x7 in
USD, in fractional quantities, and are never generated synthetically: their
bars come from the exchange's public REST API (see the API's backtest loader).
"""

from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass

SUPPORTED_EXCHANGES = {"NSE", "BSE", "NFO", "COINBASE", "KRAKEN"}
CRYPTO_EXCHANGES = {"COINBASE": "Coinbase Exchange", "KRAKEN": "Kraken"}
KNOWN_BUT_UNSUPPORTED = {"MCX": "MCX commodities are planned (Phase 2 market data)", "CDS": "Currency derivatives are planned"}


@dataclass(frozen=True)
class Instrument:
    symbol: str  # canonical "EXCHANGE:TICKER"
    exchange: str
    segment: str  # NSE_EQ | BSE_EQ | NSE_FO | CRYPTO
    kind: str  # equity | future | crypto_spot
    name: str
    lot_size: int
    tick_size: float
    base_price: float  # anchor for the synthetic generator only (0 for real-data instruments)
    currency: str = "INR"
    data_source: str = "synthetic"  # "synthetic" | "coinbase" | "kraken"
    product: str | None = None  # the exchange's own product / pair id (crypto)
    qty_step: str | None = None  # fractional quantity increment (crypto); None = whole lots
    min_qty: str | None = None  # exchange minimum order size in base units, if published
    min_notional: str | None = None  # exchange minimum order value in quote currency, if published

    @property
    def is_crypto(self) -> bool:
        return self.segment == "CRYPTO"

    @property
    def synthetic(self) -> bool:
        return self.data_source == "synthetic"

    def to_public(self) -> dict[str, object]:
        d = {k: v for k, v in asdict(self).items() if v is not None}
        d.pop("base_price")
        d["synthetic"] = self.synthetic
        if self.is_crypto:
            d["venue"] = CRYPTO_EXCHANGES[self.exchange]
            d["hours"] = "24x7"
        return d


_EQ = [
    ("RELIANCE", "Reliance Industries", 1300.0),
    ("TCS", "Tata Consultancy Services", 3400.0),
    ("INFY", "Infosys", 1550.0),
    ("HDFCBANK", "HDFC Bank", 1000.0),
    ("ICICIBANK", "ICICI Bank", 1350.0),
    ("SBIN", "State Bank of India", 850.0),
    ("AXISBANK", "Axis Bank", 1150.0),
    ("KOTAKBANK", "Kotak Mahindra Bank", 2100.0),
    ("ITC", "ITC", 420.0),
    ("LT", "Larsen & Toubro", 3700.0),
    ("BHARTIARTL", "Bharti Airtel", 1950.0),
    ("HINDUNILVR", "Hindustan Unilever", 2400.0),
    ("BAJFINANCE", "Bajaj Finance", 950.0),
    ("MARUTI", "Maruti Suzuki", 12500.0),
    ("SUNPHARMA", "Sun Pharmaceutical", 1700.0),
    ("WIPRO", "Wipro", 260.0),
    ("TATASTEEL", "Tata Steel", 160.0),
    ("ADANIENT", "Adani Enterprises", 2400.0),
    ("ASIANPAINT", "Asian Paints", 2400.0),
    ("TITAN", "Titan Company", 3500.0),
]

_FUT = [
    ("NIFTY-FUT", "NIFTY 50 continuous future", 65, 26000.0),
    ("BANKNIFTY-FUT", "NIFTY BANK continuous future", 30, 59000.0),
    ("RELIANCE-FUT", "Reliance continuous future", 500, 1305.0),
    ("SBIN-FUT", "SBI continuous future", 750, 855.0),
]


def _build() -> dict[str, Instrument]:
    out: dict[str, Instrument] = {}
    for t, n, p in _EQ:
        out[f"NSE:{t}"] = Instrument(f"NSE:{t}", "NSE", "NSE_EQ", "equity", n, 1, 0.05, p)
    for t, n, p in _EQ[:8]:
        out[f"BSE:{t}"] = Instrument(f"BSE:{t}", "BSE", "BSE_EQ", "equity", n, 1, 0.05, p)
    for t, n, lot, p in _FUT:
        out[f"NFO:{t}"] = Instrument(f"NFO:{t}", "NFO", "NSE_FO", "future", n, lot, 0.05, p)
    return out


# Venue-pinned spot crypto. Increments and minimums are the exchanges' own published values
# (checked 2026-12-11): Coinbase GET https://api.exchange.coinbase.com/products/<id> (base_increment 0.00000001,
# quote_increment 0.01, min_market_funds 1 USD); Kraken GET https://api.kraken.com/0/public/AssetPairs
# (lot_decimals 8; tick_size XBTUSD 0.1, ETHUSD 0.01, SOLUSD 0.01; ordermin 0.00006 / 0.002 / 0.05; costmin 0.5 USD).
_CRYPTO = [
    # (exchange, ticker, name, product, tick, qty_step, min_qty, min_notional)
    ("COINBASE", "BTCUSD", "Bitcoin / US Dollar (Coinbase Exchange)", "BTC-USD", 0.01, "0.00000001", None, "1"),
    ("COINBASE", "ETHUSD", "Ethereum / US Dollar (Coinbase Exchange)", "ETH-USD", 0.01, "0.00000001", None, "1"),
    ("COINBASE", "SOLUSD", "Solana / US Dollar (Coinbase Exchange)", "SOL-USD", 0.01, "0.00000001", None, "1"),
    ("KRAKEN", "BTCUSD", "Bitcoin / US Dollar (Kraken)", "XBTUSD", 0.1, "0.00000001", "0.00006", "0.5"),
    ("KRAKEN", "ETHUSD", "Ethereum / US Dollar (Kraken)", "ETHUSD", 0.01, "0.00000001", "0.002", "0.5"),
    ("KRAKEN", "SOLUSD", "Solana / US Dollar (Kraken)", "SOLUSD", 0.01, "0.00000001", "0.05", "0.5"),
]


def _build_crypto() -> dict[str, Instrument]:
    out: dict[str, Instrument] = {}
    for ex, t, n, prod, tick, step, mq, mn in _CRYPTO:
        out[f"{ex}:{t}"] = Instrument(
            f"{ex}:{t}", ex, "CRYPTO", "crypto_spot", n, 1, tick, 0.0, currency="USD", data_source=ex.lower(),
            product=prod, qty_step=step, min_qty=mq, min_notional=mn,
        )
    return out


INSTRUMENTS: dict[str, Instrument] = _build() | _build_crypto()


def normalize_symbol(symbol: str) -> str:
    s = symbol.strip().upper()
    if ":" not in s:
        s = f"NSE:{s}"
    return s


def get_instrument(symbol: str) -> Instrument | None:
    return INSTRUMENTS.get(normalize_symbol(symbol))


def search_instruments(q: str = "", limit: int = 50) -> list[Instrument]:
    ql = q.strip().upper()
    hits = [
        i
        for i in INSTRUMENTS.values()
        if not ql or ql in i.symbol or ql in i.name.upper()
    ]
    # exact ticker first, then alphabetical: deterministic ordering
    hits.sort(key=lambda i: (i.symbol.split(":")[1] != ql, i.symbol))
    return hits[:limit]


def symbol_seed(*parts: str) -> int:
    h = hashlib.sha256("|".join(parts).encode()).digest()
    return int.from_bytes(h[:8], "big")
