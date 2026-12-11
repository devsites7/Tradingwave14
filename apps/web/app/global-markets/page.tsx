import type { Metadata } from "next";
import { PageHero, PageShell } from "@/components/site/PageShell";
import { MarketBoard } from "@/components/market/Board";

export const metadata: Metadata = { title: "Global Markets", description: "US, European and Asia-Pacific indices with live exchange sessions in local time and IST, global news and the economic calendar.", alternates: { canonical: "/global-markets/" } };

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Global markets" title="Wall Street to Tokyo, in your time zone." sub="S&P 500, Nasdaq, Dow, FTSE 100, DAX, CAC 40, STOXX 600, Nikkei 225, Hang Seng, Shanghai Composite and KOSPI — with exchange sessions and official holiday calendars where loaded." />
      <MarketBoard overview={{ only: ["us", "europe", "asia", "stocks"], title: "Global indices and stocks" }} sessions={{ regions: ["us", "europe", "asia"], title: "Global exchange sessions" }} news={{ initial: "global", limit: 9, title: "Global news" }} calendar />
    </PageShell>
  );
}
