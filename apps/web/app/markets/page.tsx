import type { Metadata } from "next";
import { PageHero, PageShell } from "@/components/site/PageShell";
import { MarketBoard } from "@/components/market/Board";

export const metadata: Metadata = { title: "Markets", description: "Global market dashboard: Indian, US, European and Asian indices, forex and crypto with exchange sessions, movers, news and the economic calendar. Every value shows its source, status and time.", alternates: { canonical: "/markets/" } };

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Markets" title="The global market dashboard." sub="Indices, forex, commodities and crypto with exchange sessions in local time. Live, delayed and awaiting-feed data are always labelled — nothing is simulated." />
      <MarketBoard ticker chart={{ title: "Markets in Motion" }} overview={{ title: "Global market overview" }} movers={{}} sessions={{ title: "Exchange sessions now" }} news={{ limit: 6, title: "Latest headlines" }} calendar />
    </PageShell>
  );
}
