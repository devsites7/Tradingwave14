"""Versioned Indian transaction-charge models.

Every schedule carries a version string and an effective date range; a fill
is charged with the schedule in force on its trade date, and backtest results
record the version(s) used.

!! VERIFY BEFORE RELYING ON THESE NUMBERS !!
Rates are configuration, not code. They were taken from the public sources
listed in ``sources`` (checked 2026-12-10) and must be re-verified by the
compliance owner before launch and whenever an exchange circular, the Finance
Act or a broker tariff changes. Brokerage is a *reference discount-broker
tariff*, not any specific broker's contract.

Not modelled yet: exchange-specific scrip-group surcharges, NSE clearing
charges, stamp-duty state variations, rounding of STT to whole rupees on the
contract note, options (premium-based) models.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .money import ZERO, money

CRORE = Decimal("10000000")
CHARGES_MODELS = ("india_equity_intraday", "india_equity_delivery", "india_fno_futures")


@dataclass(frozen=True)
class ModelRates:
    # brokerage per executed order = min(brokerage_cap, turnover * brokerage_pct)
    brokerage_pct: Decimal
    brokerage_cap: Decimal
    stt_buy_pct: Decimal
    stt_sell_pct: Decimal
    exchange_txn_pct: dict[str, Decimal]  # by exchange code, incl. IPFT contribution
    sebi_per_crore: Decimal
    stamp_buy_pct: Decimal
    stamp_cap_per_order: Decimal | None
    gst_pct: Decimal
    dp_charge_per_sell: Decimal = ZERO  # delivery only; pre-GST, depository + broker


@dataclass(frozen=True)
class ChargeSchedule:
    version: str
    effective_from: date
    effective_to: date | None
    models: dict[str, ModelRates]
    sources: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


@dataclass(frozen=True)
class ChargeBreakdown:
    brokerage: Decimal
    stt: Decimal
    exchange_txn: Decimal
    sebi_fee: Decimal
    stamp_duty: Decimal
    gst: Decimal
    dp_charges: Decimal
    total: Decimal
    version: str

    def to_dict(self) -> dict[str, str]:
        return {k: str(v) for k, v in self.__dict__.items()}


_P = Decimal  # readability: _P("0.025") means 0.025 percent below
_COMMON_SOURCES = (
    "NSE circular NSE/FATAX/73524 (31-Mar-2026): STT rates w.e.f. 01-Apr-2026",
    "NSE circular FA73061 (27-Feb-2026): transaction charges incl. IPFT w.e.f. 01-Mar-2026",
    "NSE 'SEBI turnover fees, STT and other levies' page: SEBI fee Rs 10/crore",
    "Indian Stamp Act amendment (2020): stamp duty on buy side 0.003% / 0.015% / 0.002%",
    "PIB Union Budget 2026-27 summary (01-Feb-2026): STT on futures 0.02% -> 0.05%",
)


def _models(fut_stt_sell: Decimal) -> dict[str, ModelRates]:
    gst = _P("18")
    return {
        "india_equity_intraday": ModelRates(
            brokerage_pct=_P("0.03"), brokerage_cap=Decimal("20"),
            stt_buy_pct=ZERO, stt_sell_pct=_P("0.025"),
            exchange_txn_pct={"NSE": _P("0.00307"), "BSE": _P("0.00375")},
            sebi_per_crore=Decimal("10"), stamp_buy_pct=_P("0.003"), stamp_cap_per_order=None, gst_pct=gst,
        ),
        "india_equity_delivery": ModelRates(
            # Reference: zero-brokerage delivery (common at discount brokers). Configure per broker.
            brokerage_pct=ZERO, brokerage_cap=ZERO,
            stt_buy_pct=_P("0.1"), stt_sell_pct=_P("0.1"),
            exchange_txn_pct={"NSE": _P("0.00307"), "BSE": _P("0.00375")},
            sebi_per_crore=Decimal("10"), stamp_buy_pct=_P("0.015"), stamp_cap_per_order=Decimal("1500"), gst_pct=gst,
            dp_charge_per_sell=Decimal("13.50"),
        ),
        "india_fno_futures": ModelRates(
            brokerage_pct=_P("0.03"), brokerage_cap=Decimal("20"),
            stt_buy_pct=ZERO, stt_sell_pct=fut_stt_sell,
            exchange_txn_pct={"NFO": _P("0.00183"), "NSE": _P("0.00183")},
            sebi_per_crore=Decimal("10"), stamp_buy_pct=_P("0.002"), stamp_cap_per_order=None, gst_pct=gst,
        ),
    }


SCHEDULES: tuple[ChargeSchedule, ...] = (
    ChargeSchedule(
        version="IN-2024.10",
        effective_from=date(2024, 10, 1),
        effective_to=date(2026, 3, 31),
        models=_models(fut_stt_sell=_P("0.02")),
        sources=_COMMON_SOURCES,
        notes=("Futures STT 0.02% (Finance (No.2) Act 2024).",),
    ),
    ChargeSchedule(
        version="IN-2026.04",
        effective_from=date(2026, 4, 1),
        effective_to=None,
        models=_models(fut_stt_sell=_P("0.05")),
        sources=_COMMON_SOURCES,
        notes=("Futures STT 0.05% (Finance Act 2026).",),
    ),
)


def schedule_for(trade_date: date) -> tuple[ChargeSchedule, bool]:
    """Schedule in force on ``trade_date``; flag True when we had to fall back
    to the oldest modelled schedule (dates before it are not modelled)."""
    for sch in SCHEDULES:
        if sch.effective_from <= trade_date and (sch.effective_to is None or trade_date <= sch.effective_to):
            return sch, False
    return SCHEDULES[0], True


@dataclass
class ChargeModel:
    """Computes charges for one executed order (one fill)."""

    name: str

    def __post_init__(self) -> None:
        if self.name not in CHARGES_MODELS:
            raise ValueError(f"unknown charges model {self.name!r}; use one of {', '.join(CHARGES_MODELS)}")

    def compute(self, side: str, qty: int, price: Decimal, exchange: str, trade_date: date) -> ChargeBreakdown:
        sch, _ = schedule_for(trade_date)
        r = sch.models[self.name]
        turnover = price * qty
        pct = Decimal("0.01")
        brokerage = min(r.brokerage_cap, turnover * r.brokerage_pct * pct) if r.brokerage_cap > 0 else ZERO
        stt = turnover * (r.stt_buy_pct if side == "buy" else r.stt_sell_pct) * pct
        try:
            txn_rate = r.exchange_txn_pct[exchange]
        except KeyError as exc:
            raise ValueError(f"{self.name} has no exchange charge for {exchange}") from exc
        exchange_txn = turnover * txn_rate * pct
        sebi = turnover * r.sebi_per_crore / CRORE
        stamp = turnover * r.stamp_buy_pct * pct if side == "buy" else ZERO
        if r.stamp_cap_per_order is not None:
            stamp = min(stamp, r.stamp_cap_per_order)
        dp = r.dp_charge_per_sell if side == "sell" else ZERO
        gst = (brokerage + exchange_txn + sebi + dp) * r.gst_pct * pct
        parts = [money(x) for x in (brokerage, stt, exchange_txn, sebi, stamp, gst, dp)]
        return ChargeBreakdown(*parts, total=sum(parts, ZERO), version=sch.version)


def describe_schedules() -> list[dict[str, object]]:
    return [
        {
            "version": s.version,
            "effective_from": s.effective_from.isoformat(),
            "effective_to": s.effective_to.isoformat() if s.effective_to else None,
            "models": {
                k: {f: (str(v) if not isinstance(v, dict) else {e: str(x) for e, x in v.items()}) for f, v in m.__dict__.items()}
                for k, m in s.models.items()
            },
            "sources": list(s.sources),
            "notes": list(s.notes),
            "verified": False,
        }
        for s in SCHEDULES
    ]


# --------------------------------------------------------------------------
# Spot crypto: exchange taker fee only (no Indian levies; quoted in USD)
# --------------------------------------------------------------------------
#
# Backtests fill at market (next bar open, stops), i.e. as a *taker*, so each fill pays the exchange's
# published BASE-TIER taker fee (the tier a new account with no 30-day volume is in). Values were read from the
# exchanges' official fee pages on 2026-12-11 and must be re-checked when the exchanges change their schedules:
#
#   Coinbase Exchange  https://exchange.coinbase.com/fees  -> "Up to $10k": taker 0.60%, maker 0.40%
#   Kraken Pro         https://www.kraken.com/pro/fees     -> Tier 1 ($0+) spot: maker 0.40%, taker 0.80%
#
# Not modelled: volume-tier discounts, Kraken's "-0.02% on selected discounted pairs" promotion, KFEE credits,
# deposit/withdrawal/funding fees, spreads beyond the configured slippage, taxes. The fee is rounded half-up to
# the cent per fill.

CRYPTO_CHARGES_MODELS = ("crypto_spot_taker",)
ALL_CHARGES_MODELS = CHARGES_MODELS + CRYPTO_CHARGES_MODELS


@dataclass(frozen=True)
class CryptoFeeSchedule:
    version: str
    exchange: str
    venue: str
    taker_pct: Decimal  # percent of notional
    maker_pct: Decimal  # informational; fills in the simulator are taker fills
    source_url: str
    checked: date


CRYPTO_FEE_SCHEDULES: dict[str, CryptoFeeSchedule] = {
    "COINBASE": CryptoFeeSchedule(
        version="COINBASE-EXCHANGE-BASE-2026.12", exchange="COINBASE", venue="Coinbase Exchange",
        taker_pct=_P("0.60"), maker_pct=_P("0.40"),
        source_url="https://exchange.coinbase.com/fees", checked=date(2026, 12, 11),
    ),
    "KRAKEN": CryptoFeeSchedule(
        version="KRAKEN-PRO-TIER1-2026.12", exchange="KRAKEN", venue="Kraken Pro",
        taker_pct=_P("0.80"), maker_pct=_P("0.40"),
        source_url="https://www.kraken.com/pro/fees", checked=date(2026, 12, 11),
    ),
}


@dataclass(frozen=True)
class CryptoFeeBreakdown:
    exchange_fee: Decimal
    total: Decimal
    version: str
    currency: str = "USD"

    def to_dict(self) -> dict[str, str]:
        return {k: str(v) for k, v in self.__dict__.items()}


@dataclass
class CryptoTakerFeeModel:
    """Per-fill exchange taker fee for venue-pinned spot crypto (``qty`` may be fractional)."""

    name: str = "crypto_spot_taker"

    def compute(self, side: str, qty: Decimal | int, price: Decimal, exchange: str, trade_date: date) -> CryptoFeeBreakdown:
        try:
            sch = CRYPTO_FEE_SCHEDULES[exchange]
        except KeyError as exc:
            raise ValueError(f"{self.name} has no fee schedule for {exchange}") from exc
        fee = money(price * Decimal(qty) * sch.taker_pct * Decimal("0.01"))
        return CryptoFeeBreakdown(exchange_fee=fee, total=fee, version=sch.version)


def charge_model_for(name: str) -> ChargeModel | CryptoTakerFeeModel:
    if name in CRYPTO_CHARGES_MODELS:
        return CryptoTakerFeeModel(name)
    return ChargeModel(name)


def describe_crypto_fees() -> list[dict[str, object]]:
    return [
        {
            "model": "crypto_spot_taker", "version": s.version, "exchange": s.exchange, "venue": s.venue,
            "taker_pct": str(s.taker_pct), "maker_pct": str(s.maker_pct), "currency": "USD",
            "applied": "taker fee on every simulated fill (market/stop orders take liquidity)",
            "source_url": s.source_url, "checked": s.checked.isoformat(),
        }
        for s in CRYPTO_FEE_SCHEDULES.values()
    ]
