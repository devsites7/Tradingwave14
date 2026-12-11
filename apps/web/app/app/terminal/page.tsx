"use client";
import { PageHeader } from "@/components/ui";
import { MarketsInMotion } from "@/components/market/MarketsInMotion";
import { ConnectionNotice } from "@/components/market/Status";

/* The terminal charts real gateway data only: live crypto (Coinbase / Kraken), ECB daily reference FX, and an explicit
   AWAITING FEED state for markets without a permitted provider. Backtests keep their own, clearly labelled, bars. */
export default function TerminalPage() {
  return (
    <>
      <PageHeader eyebrow="Markets" title="Terminal" subtitle="Charts, indicators and watchlist from TradingWave's market gateway. Every price shows its provider, exchange, update time and status; markets without a permitted feed show AWAITING FEED instead of a number." />
      <ConnectionNotice className="mb-3" />
      <MarketsInMotion height={520} />
    </>
  );
}
