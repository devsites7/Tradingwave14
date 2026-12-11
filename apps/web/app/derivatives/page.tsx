import type { Metadata } from "next";
import Link from "next/link";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";
import { MarketBoard } from "@/components/market/Board";
import { AwaitingFeed } from "@/components/market/Status";

export const metadata: Metadata = { title: "Derivatives", description: "Index and stock futures & options on NSE (NFO): sessions, product basics, risk disclosures and option-chain data once a licensed F&O feed is connected.", alternates: { canonical: "/derivatives/" } };

const BASICS = [
  ["Futures", "An obligation to buy or sell the underlying at a set price on expiry. Marked to market daily; margin is required up front."],
  ["Options", "The right, not the obligation, to buy (call) or sell (put) at the strike. NSE index options are European-style and cash-settled."],
  ["Lot sizes & expiries", "Contracts trade in exchange-set lot sizes with exchange-set expiry calendars, both revised from time to time by NSE under SEBI rules."],
  ["Margins", "Exchanges and brokers require SPAN plus exposure margin; option sellers face potentially unlimited losses."],
];

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Derivatives · NFO" title="Futures & options, with the risk in plain sight." sub="Index and stock derivatives on NSE's F&O segment. Option chains, open interest and Greeks appear once a licensed F&O feed is connected — until then, no numbers are shown." />
      <MarketBoard chart={{ defaultId: "NIFTY50", title: "NIFTY 50 chart", sub: "Index derivatives reference the NIFTY 50 and NIFTY Bank indices. The chart fills once a permitted NSE feed is connected." }} overview={{ only: ["fno"], title: "NFO futures & options" }} sessions={{ regions: ["india"], title: "NFO and cash-market sessions" }} news={{ initial: "stocks", limit: 6 }}>
        <Block eyebrow="Option chain" title="Option chain & open interest">
          <AwaitingFeed title="Awaiting licensed F&O feed">Strike-wise open interest, implied volatility and Greeks need a licensed NSE F&O data feed. TradingWave does not estimate or simulate them.</AwaitingFeed>
        </Block>
        <Block eyebrow="Education" title="Derivatives basics" sub="General education, not advice.">
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
            {BASICS.map(([t, d]) => <div key={t} className="card-premium p-5"><h3 className="font-semibold">{t}</h3><p className="mt-2 text-sm leading-relaxed text-muted">{d}</p></div>)}
          </div>
          <div className="mt-6 rounded-2xl border border-warn/30 bg-warn/5 p-5 text-sm leading-relaxed text-muted">
            <strong className="text-fg">Risk disclosure.</strong> SEBI&apos;s studies of individual traders in equity F&O have found that a large majority incurred net losses. Derivatives are leveraged; losses can exceed the margin deposited. <Link href="/learn/options-basics" className="text-accent underline">Read options basics</Link> · <Link href="/legal/risk-disclosure" className="text-accent underline">Risk disclosure</Link>
          </div>
        </Block>
      </MarketBoard>
    </PageShell>
  );
}
