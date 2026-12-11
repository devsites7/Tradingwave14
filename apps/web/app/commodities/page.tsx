import type { Metadata } from "next";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";
import { MarketBoard } from "@/components/market/Board";

export const metadata: Metadata = { title: "Commodities", description: "MCX gold, silver and crude oil with session hours, plus commodity news and education. Prices appear once a licensed MCX feed is connected.", alternates: { canonical: "/commodities/" } };

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Commodities · MCX" title="Gold, silver and energy — on India's commodity exchange." sub="MCX near-month contracts for gold, silver and crude oil. MCX trades from 09:00 IST into the late evening, so it often moves with US markets after Indian equities close." />
      <MarketBoard overview={{ only: ["commodity"], title: "MCX and global commodities" }} sessions={{ regions: ["india", "commodity"], title: "MCX and global commodity sessions" }} news={{ initial: "commodities", limit: 6, title: "Commodity news" }}>
        <Block eyebrow="How MCX works" title="Commodity futures basics" sub="General education, not advice.">
          <div className="grid gap-4 md:grid-cols-3">
            {[["Session", "09:00 IST to 23:30 IST while the US observes daylight-saving time, and to 23:55 IST otherwise. MCX publishes its own holiday calendar, often with evening-only sessions."],
              ["Contracts", "Each commodity has exchange-defined lot sizes, tick sizes and expiry months; mini and micro variants exist for some metals."],
              ["Drivers", "International benchmark prices, the USD/INR exchange rate and import duties all feed into MCX prices."]].map(([t, d]) => <div key={t} className="card-premium p-5"><h3 className="font-semibold">{t}</h3><p className="mt-2 text-sm leading-relaxed text-muted">{d}</p></div>)}
          </div>
        </Block>
      </MarketBoard>
    </PageShell>
  );
}
