/**
 * Venue-pinned spot crypto instruments. Backtests on these run on REAL historical candles from the named exchange's
 * public API (Coinbase Exchange or Kraken), in USD; one series never mixes exchanges. Indian instruments stay on
 * clearly labelled synthetic bars.
 */
export const CRYPTO_VENUES: Record<string, string> = { COINBASE: "Coinbase Exchange", KRAKEN: "Kraken" };

export const CRYPTO_SYMBOLS = [
  "COINBASE:BTCUSD", "COINBASE:ETHUSD", "COINBASE:SOLUSD",
  "KRAKEN:BTCUSD", "KRAKEN:ETHUSD", "KRAKEN:SOLUSD",
] as const;

/** Timeframes the backtester accepts for crypto (adds 4h; 1d = one UTC calendar day). */
export const CRYPTO_TIMEFRAMES = ["1m", "3m", "5m", "10m", "15m", "30m", "1h", "4h", "1d"];

export const isCryptoSymbol = (s: string | null | undefined) => !!s && s.toUpperCase().split(":")[0] in CRYPTO_VENUES;

/** "coinbase" | "kraken" (backtest data_source) -> venue label; null for synthetic / unknown. */
export const realDataVenue = (dataSource: string | null | undefined): string | null =>
  dataSource ? CRYPTO_VENUES[dataSource.toUpperCase()] ?? null : null;
