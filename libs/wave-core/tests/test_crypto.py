"""Venue-pinned spot crypto: instruments, real-candle Bars, fractional quantities, taker fees, validation.

The OHLC rows below are hand-written test fixtures for engine arithmetic only; they are not market data and
never leave the test suite.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest

from helpers import base_dsl
from wave_core.backtest import BacktestConfig, engine_config_for, run_backtest
from wave_core.bars import Bars, bars_from_exchange_candles
from wave_core.charges import CRYPTO_FEE_SCHEDULES, CryptoTakerFeeModel, charge_model_for
from wave_core.dsl import StrategyDSL
from wave_core.engine import Portfolio, RuntimeState, StrategyEngine
from wave_core.instruments import get_instrument, search_instruments
from wave_core.paper import default_charges_model
from wave_core.synthetic import SyntheticDataError, generate_bars
from wave_core.validator import validate_dsl

T0 = int(datetime(2026, 11, 2, tzinfo=UTC).timestamp())
FLAT = (100.0, 100.4, 99.6, 100.0)


def candles(rows: list[tuple[float, float, float, float]], sec: int = 3600) -> list[tuple[int, float, float, float, float, float]]:
    return [(T0 + k * sec, o, h, lo, c, 1.5) for k, (o, h, lo, c) in enumerate(rows)]


def cbars(rows: list[tuple[float, float, float, float]], tf: str = "1h", sec: int = 3600) -> Bars:
    meta = {"source": "test-fixture", "provider": "coinbase", "exchange": "COINBASE", "venue": "Coinbase Exchange"}
    return bars_from_exchange_candles(candles(rows, sec), tf, meta)


def crypto_dsl(symbol: str = "COINBASE:BTCUSD", sizing: tuple[str, float] = ("pct_capital", 50), **over: Any) -> dict[str, Any]:
    d = base_dsl(
        timeframe="1h", instruments=[symbol], sizing={"mode": sizing[0], "value": sizing[1]},
        entry={"side": "long", "conditions": [{"left": {"price": "close"}, "op": "crosses_above", "right": {"value": 101.0}}]},
        exit={"conditions": [{"left": {"price": "close"}, "op": "<", "right": {"value": 1.0}}]},
        risk={"stop_loss_pct": None, "target_pct": None, "trailing_sl_pct": None, "partial_booking": []},
    )
    d.pop("session")
    d.update(over)
    return d


def run(dsl: dict[str, Any], bars: Bars, symbol: str = "COINBASE:BTCUSD", capital: str = "1000", slip: str = "0"):
    s = StrategyDSL.model_validate(dsl)
    return run_backtest(s, bars, BacktestConfig(symbol, Decimal(capital), "crypto_spot_taker", Decimal(slip)))


# ---- instruments -----------------------------------------------------------------


def test_six_venue_pinned_instruments() -> None:
    syms = {i.symbol for i in search_instruments("USD", 200) if i.is_crypto}
    assert syms == {f"{e}:{t}" for e in ("COINBASE", "KRAKEN") for t in ("BTCUSD", "ETHUSD", "SOLUSD")}
    btc = get_instrument("KRAKEN:BTCUSD")
    assert btc is not None and btc.product == "XBTUSD" and btc.currency == "USD" and btc.segment == "CRYPTO"
    pub = btc.to_public()
    assert pub["synthetic"] is False and pub["data_source"] == "kraken" and pub["venue"] == "Kraken" and pub["hours"] == "24x7"
    assert "base_price" not in pub
    nse = get_instrument("NSE:RELIANCE")
    assert nse is not None and nse.to_public()["synthetic"] is True and nse.currency == "INR"


def test_synthetic_generator_refuses_crypto() -> None:
    with pytest.raises(SyntheticDataError, match="real coinbase exchange data only"):
        generate_bars("COINBASE:BTCUSD", "1h", date(2025, 1, 1), date(2025, 1, 2))


def test_backtest_refuses_synthetic_bars_for_crypto() -> None:
    bars = cbars([FLAT] * 5)
    fake = Bars(bars.ts, bars.close_ts, bars.open, bars.high, bars.low, bars.close, bars.volume, bars.day_id, "1h", synthetic=True)
    with pytest.raises(ValueError, match="real exchange bars"):
        run(crypto_dsl(), fake)


# ---- bars ---------------------------------------------------------------------------


def test_exchange_candles_to_bars_utc() -> None:
    b = bars_from_exchange_candles(list(reversed(candles([FLAT, FLAT], 86400))), "1d")
    assert not b.synthetic and len(b) == 2
    assert b.ts[0] == datetime(2026, 11, 2, tzinfo=UTC)
    assert b.close_ts[0] == datetime(2026, 11, 3, tzinfo=UTC)  # 1d = one UTC calendar day
    assert b.day_id[1] - b.day_id[0] == 1


def test_exchange_candles_rejects_bad_rows() -> None:
    with pytest.raises(ValueError, match="aligned"):
        bars_from_exchange_candles([(T0 + 5, 1, 1, 1, 1, 1)], "1h")
    with pytest.raises(ValueError, match="inconsistent"):
        bars_from_exchange_candles([(T0, 10, 9, 8, 11, 1)], "1h")


# ---- fractional quantities -------------------------------------------------------------


def test_fractional_pct_capital_sizing_floors_to_step() -> None:
    rows = [FLAT] * 3 + [(100.0, 102.5, 99.9, 102.0), (103.0, 103.5, 102.5, 103.0), (103.0, 103.2, 102.8, 103.0)]
    res = run(crypto_dsl(), cbars(rows))
    t = res.trades[0]
    # 50% of 1000 USD at 103.00 = 4.85436893203... -> floored to 1e-8
    assert t["qty"] == pytest.approx(4.85436893)
    assert isinstance(t["qty"], float)
    assert res.fills[0]["qty"] == pytest.approx(4.85436893)
    fee = Decimal("103.00") * Decimal("4.85436893") * Decimal("0.006")
    assert Decimal(res.fills[0]["charges"]["exchange_fee"]) == fee.quantize(Decimal("0.01"))
    assert res.config["currency"] == "USD"
    assert res.charges_versions == [CRYPTO_FEE_SCHEDULES["COINBASE"].version]


def test_fixed_fractional_qty_and_pnl() -> None:
    rows = [FLAT] * 3 + [(100.0, 102.5, 99.9, 102.0), (110.0, 111.0, 109.0, 110.0), (120.0, 121.0, 119.0, 120.0)]
    res = run(crypto_dsl(sizing=("fixed_qty", 0.0125)), cbars(rows), capital="10000")
    t = res.trades[0]
    assert t["qty"] == pytest.approx(0.0125)
    assert t["entry"] == pytest.approx(110.0) and t["exit"] == pytest.approx(120.0)
    assert t["gross_pnl"] == pytest.approx(0.13)  # 10 * 0.0125 = 0.125 -> 0.13 (cents, half-up)
    # fees: 110*0.0125*0.6% = 0.00825 -> 0.01 ; 120*0.0125*0.6% = 0.009 -> 0.01
    assert t["charges"] == pytest.approx(0.02)
    assert t["pnl"] == pytest.approx(0.11)


def test_below_exchange_minimum_is_skipped() -> None:
    rows = [FLAT] * 3 + [(100.0, 102.5, 99.9, 102.0), (103.0, 103.5, 102.5, 103.0), (103.0, 103.2, 102.8, 103.0)]
    # Kraken BTC minimum order is 0.00006 BTC; capital of 0.004 USD buys far less
    res = run(crypto_dsl("KRAKEN:BTCUSD"), cbars(rows), symbol="KRAKEN:BTCUSD", capital="0.004")
    assert res.trades == []
    assert any("below the exchange minimum" in n for n in res.notes)


def test_partial_booking_with_fractional_qty() -> None:
    rows = [FLAT] * 3 + [(100.0, 102.5, 99.9, 102.0), (103.0, 103.5, 102.5, 103.0), (103.0, 106.0, 102.9, 105.0)]
    d = crypto_dsl(sizing=("fixed_qty", 0.3), risk={"stop_loss_pct": None, "target_pct": None, "trailing_sl_pct": None,
                                                    "partial_booking": [{"at_pct": 2.0, "qty_pct": 50}]})
    res = run(d, cbars(rows), capital="10000")
    qtys = [t["qty"] for t in res.trades]
    assert qtys == [pytest.approx(0.15), pytest.approx(0.15)]
    assert res.trades[0]["reason"] == "partial_2pct"


def test_runtime_state_roundtrip_keeps_decimal_qty() -> None:
    rows = [FLAT] * 3 + [(100.0, 102.5, 99.9, 102.0), (103.0, 103.5, 102.5, 103.0)]
    bars = cbars(rows)
    s = StrategyDSL.model_validate(crypto_dsl(sizing=("fixed_qty", 0.5)))
    eng = StrategyEngine(s, bars, engine_config_for("COINBASE:BTCUSD", "crypto_spot_taker", Decimal("0")))
    st, pf = RuntimeState(), Portfolio(cash=Decimal("1000"))
    for i in range(len(bars)):
        eng.process_bar(i, st, pf)
    back = RuntimeState.from_dict(st.to_dict())
    assert back.position is not None and back.position.qty == Decimal("0.5") and isinstance(back.position.qty, Decimal)


def test_indian_quantities_stay_integers() -> None:
    cfg = engine_config_for("NSE:RELIANCE", "india_equity_delivery", Decimal("0"))
    assert cfg.qty_step is None
    s = StrategyDSL.model_validate(base_dsl(session=None))
    from helpers import make_bars

    eng = StrategyEngine(s, make_bars([FLAT] * 3), cfg)
    q = eng.size(Decimal("103"), Decimal("100000"))
    assert isinstance(q, int) and q == 97  # 10% of 100000 / 103 = 97.08 -> 97


# ---- charges --------------------------------------------------------------------------


def test_crypto_taker_fees_per_exchange() -> None:
    m = charge_model_for("crypto_spot_taker")
    assert isinstance(m, CryptoTakerFeeModel)
    cb = m.compute("buy", Decimal("0.5"), Decimal("90000"), "COINBASE", date(2026, 12, 1))
    kr = m.compute("sell", Decimal("0.5"), Decimal("90000"), "KRAKEN", date(2026, 12, 1))
    assert cb.total == Decimal("270.00")  # 45,000 * 0.60%
    assert kr.total == Decimal("360.00")  # 45,000 * 0.80%
    assert cb.to_dict()["currency"] == "USD"
    with pytest.raises(ValueError):
        m.compute("buy", 1, Decimal("1"), "NSE", date(2026, 1, 1))
    for s in CRYPTO_FEE_SCHEDULES.values():
        assert s.source_url.startswith("https://")


def test_charges_model_must_match_instrument() -> None:
    with pytest.raises(ValueError, match="crypto_spot_taker"):
        engine_config_for("COINBASE:BTCUSD", "india_equity_delivery", Decimal("0"))
    with pytest.raises(ValueError, match="crypto instruments only"):
        engine_config_for("NSE:RELIANCE", "crypto_spot_taker", Decimal("0"))
    s = StrategyDSL.model_validate(crypto_dsl())
    assert default_charges_model(s, get_instrument("KRAKEN:ETHUSD")) == "crypto_spot_taker"  # type: ignore[arg-type]


# ---- validation -------------------------------------------------------------------------


def test_validator_accepts_crypto_and_4h() -> None:
    r = validate_dsl(crypto_dsl(timeframe="4h"))
    assert r.valid, r.errors
    r = validate_dsl(crypto_dsl(sizing=("fixed_qty", 0.001)))
    assert r.valid, r.errors


@pytest.mark.parametrize(
    "over,code,needle",
    [
        ({"sizing": {"mode": "lots", "value": 1}}, "SEGMENT", "lots"),
        ({"sizing": {"mode": "fixed_qty", "value": 0.000000001}}, "SIZING", "multiple"),
        ({"entry": {"side": "short", "conditions": [{"left": {"price": "close"}, "op": "<", "right": {"value": 1.0}}]}}, "SEGMENT", "short"),
        ({"session": {"start": "09:20", "end": "15:10", "square_off": "15:15"}}, "SESSION", "24x7"),
        ({"instruments": ["COINBASE:BTCUSD", "NSE:RELIANCE"]}, "SEGMENT", "mixed"),
        ({"instruments": ["COINBASE:BTCUSD", "KRAKEN:BTCUSD"]}, "SEGMENT", "one crypto exchange"),
    ],
)
def test_validator_crypto_rules(over: dict[str, Any], code: str, needle: str) -> None:
    r = validate_dsl(crypto_dsl() | over)
    assert not r.valid
    assert any(e.code == code and needle in e.message for e in r.errors), r.errors


def test_kraken_min_qty_in_validator() -> None:
    r = validate_dsl(crypto_dsl("KRAKEN:SOLUSD", sizing=("fixed_qty", 0.01)))
    assert any("minimum order size is 0.05" in e.message for e in r.errors)


def test_4h_rejected_for_indian_instruments() -> None:
    r = validate_dsl(base_dsl(timeframe="4h"))
    assert any(e.code == "TIMEFRAME" for e in r.errors)
