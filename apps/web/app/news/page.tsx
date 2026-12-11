import type { Metadata } from "next";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";
import { NewsGrid } from "@/components/market/News";

export const metadata: Metadata = { title: "Market News", description: "Market and economy headlines from official and licensed sources — Federal Reserve, ECB and SEC releases — deduplicated, attributed and linked to the original.", alternates: { canonical: "/news/" } };

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Market news" title="Stay Ahead of the Markets." sub="Headlines from publishers whose terms allow reuse with attribution, and from licensed news providers when connected. We show the headline, publisher and time, and link to the original — articles are never republished." />
      <Block title="Latest headlines" sub="Filters: India, Global, Stocks, Commodities, Forex, Crypto, Economy, Corporate. Categories without a licensed source say so instead of showing filler.">
        <NewsGrid limit={60} />
      </Block>
      <Block title="Sources and terms" sub="Official feeds currently enabled, and why some are not.">
        <ul className="grid gap-3 text-sm text-muted md:grid-cols-2">
          <li className="card-premium p-4"><strong className="text-fg">Federal Reserve Board</strong> — public domain; the Board is cited as source.</li>
          <li className="card-premium p-4"><strong className="text-fg">European Central Bank</strong> — free use with the ECB cited as source.</li>
          <li className="card-premium p-4"><strong className="text-fg">U.S. SEC</strong> — U.S. government work; fair-access policy observed.</li>
          <li className="card-premium p-4"><strong className="text-fg">Not enabled</strong> — RBI (deep links need prior permission), Bank of England (non-commercial only), commercial publishers (no reuse permission). Licensed market news appears once a provider key is configured.</li>
        </ul>
      </Block>
    </PageShell>
  );
}
