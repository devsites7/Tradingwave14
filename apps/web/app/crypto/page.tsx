import type { Metadata } from "next";
import { PageHero, PageShell } from "@/components/site/PageShell";
import { MarketBoard } from "@/components/market/Board";

export const metadata: Metadata = { title: "Crypto", description: "Live Bitcoin, Ethereum, Solana and XRP prices and charts from public exchange data (Coinbase Exchange, Kraken fallback), plus 24-hour crypto movers.", alternates: { canonical: "/crypto/" } };

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Crypto · 24×7" title="Crypto markets, streaming live." sub="Prices stream from Coinbase Exchange public market data with Kraken as fallback, through TradingWave's gateway. Change is measured over a rolling 24 hours. Crypto assets are highly volatile; check the tax and regulatory position where you live before trading." />
      <MarketBoard chart={{ defaultId: "BTCUSD", title: "Live crypto chart" }} overview={{ only: ["crypto"], title: "Major crypto assets" }} movers={{ tabs: ["cg", "cl"], title: "24h crypto movers" }} news={{ initial: "crypto", limit: 6, title: "Crypto news" }} />
    </PageShell>
  );
}
