# TradingWave v14 — Public Market Data Integration (zero-cost provider strategy)

Status: implemented. No paid subscription is activated; adding one needs the owner's approval and a documented licence.

## 1. Providers

| Provider | Use | Permission basis | Public by default |
|---|---|---|---|
| Coinbase Exchange (`ws-feed` ticker + heartbeat, REST candles/stats) | Live crypto, primary | `not_required` (public market data, attributed) | Yes |
| Kraken (WebSocket v2 ticker + trade + heartbeat, REST OHLC/Ticker) | Live crypto, fallback and pinned venue | `not_required` | Yes |
| Frankfurter / ECB | FX reference rates | `not_required` | Yes, labelled DAILY REFERENCE |
| EODHD, Twelve Data, Finnhub | Indices, equities, FX, commodities, news, calendar | `not_documented` until licensed | No |
| TrueData | NSE / NFO / BSE / MCX | `not_documented`; adapter returns nothing until written API + display permission | No |
| Angel One SmartAPI | Private broker/customer integration | `private_only` | Never |

Rules (`services/api/tw_api/modules/market_gateway/policy.py`):

* A provider feeds public visitors only if it is configured, its permission is satisfied and an admin has not disabled it.
* Permission for a keyed vendor is documented in deployment config, not the admin UI:
  `MARKET_PROVIDER_PERMISSIONS={"eodhd":{"commercial_use":true,"public_display":true,"reference":"<licence / contract ref>"}}`.
  Both rights and a reference are required. Do not list personal/internal free plans.
* Admins can disable any provider and re-enable only permitted ones (`/admin/market`, MFA, reason, audit log).
* Enable/disable is persisted in `platform_settings` (`md.provider.<name>`) and mirrored to the shared cache.

## 2. Live crypto (Phase 1)

* `StreamHub` keeps one upstream socket per exchange regardless of visitor count.
* Coinbase subscribes `ticker` + `heartbeat`; Kraken v2 subscribes `ticker` + `trade` (heartbeats arrive automatically).
* Heartbeat watchdog: no message for `MARKET_STREAM_HEARTBEAT_TIMEOUT` (30 s) → the socket is torn down and reconnected.
* Reconnect: jittered exponential backoff (2, 4, 8 … 60 s), reset after a successful connection.
* Trades are folded into 1-minute OHLCV candles per exchange (`CandleBuilder`) and pushed as `bars` messages.
* Instrument ids: `BTCUSD` = primary healthy exchange (Coinbase, else Kraken; equivalent spot BTC/USD);
  `BTCUSD@COINBASE`, `BTCUSD@KRAKEN` = one exchange only, no fallback. Every quote and bar names its `provider` / `venue`;
  prices from different exchanges are never blended, and the chart ignores live updates from an exchange other than the
  one its history came from.
* Historical candles: 1m, 3m, 5m, 15m, 30m, 1h, 4h, 1d (and 1w). Coinbase builds 3m/30m/4h/1w from native granularities;
  Kraken uses native 240-minute candles for 4h.

## 3. Forex (Phase 2)

EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/INR (+ more crosses) from ECB reference rates via Frankfurter, status
`daily_reference` (never `live`), daily/weekly charts only. A licensed real-time FX adapter plugs into the same `Provider`
interface and the same instrument ids (`twelvedata` / `eodhd` symbols are already mapped).

## 4. Indian and global markets (Phases 3–4)

Catalogue includes NIFTY 50, BANK NIFTY, FINNIFTY, SENSEX, NIFTY IT, NIFTY MIDCAP 100, NSE/BSE shares, NFO futures and
option chains, MCX gold, silver, crude, natural gas, copper, zinc, aluminium, lead and mini contracts, US/European/Asian
stocks, global indices, global commodities and FX crosses. Without a permitted provider every one of them returns
`price: null` and `AWAITING FEED`.

## 5. Gateway (Phase 5)

Endpoints kept: `/market/snapshot`, `/market/bars`, `/market/movers`, `/market/sessions`, `/market/catalog`,
`/market/health`, `WS /market/stream`. Added: `/admin/market/providers` (GET, PUT `/{name}`).
Visitor protection: bounded per-client queues (oldest dropped), `MARKET_STREAM_MAX_PER_IP`, `MARKET_STREAM_MAX_CLIENTS`,
`MARKET_STREAM_ALLOWED_ORIGINS`. Visitors never trigger upstream calls: the hub polls the shared, single-flight cache.

## 6. Status labels (Phase 6)

| Status | Meaning |
|---|---|
| LIVE | Streamed / real-time from the named exchange |
| DELAYED | Vendor/exchange-delayed data |
| DAILY REFERENCE | Official once-a-day fix (ECB) |
| STALE | Real value older than the provider's freshness budget while the market is open |
| MARKET CLOSED | Last printed value; market closed / holiday / weekend / pre-open / break |
| AWAITING FEED | No permitted provider: no number shown |
| OFFLINE | Provider configured but unreachable with nothing cached |

Each quote: `provider`, `source`, `exchange_name`, `last_update`, `status`, `instrument_id`.

## 7. Tests (Phase 9)

`services/api/tests/test_market_v14.py` (CI, no network) covers Coinbase and Kraken streams, failover, venue isolation,
reconnect backoff, heartbeat watchdog, all timeframes, 4h aggregation accuracy, trade-to-candle accuracy, stale and
market-closed labels, missing data, rate limits, 250 concurrent visitors on one upstream, permission enforcement and the
admin API. `services/api/scripts/market_smoke.py` runs the same checks against the real exchanges.
