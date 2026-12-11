import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Phone } from "lucide-react";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";

export const metadata: Metadata = { title: "About Us", description: "TradingWave builds market intelligence and systematic-trading technology for India first: honest market data, rule-based strategy tools, deterministic backtesting and risk-first automation.", alternates: { canonical: "/about/" } };

const PRINCIPLES = [
  ["Never fabricate", "Every price, headline and calendar value shows its source, status and time. When we do not have a licensed source, we say so instead of filling the gap."],
  ["Rules over hunches", "Strategies are written down as versioned rules that can be validated, backtested and audited."],
  ["Reproducible by design", "The same strategy, data and settings always give the same backtest — with Indian transaction costs included."],
  ["Risk first", "Exits, sizing and account security come before features. Live execution stays locked until regulation and brokers allow it."],
  ["Education, not advice", "We explain how markets and tools work. We do not publish buy/sell calls; research will come only from SEBI-registered analysts."],
  ["India first, global next", "NSE, BSE, NFO and MCX first; other markets are added per jurisdiction after legal review."],
];

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="About TradingWave" title="Trade Smarter. Automate Better." sub="TradingWave is a market-intelligence portal and an algorithmic-trading platform in one: follow global markets with honestly labelled data, then turn ideas into rules, test them and rehearse them — with risk built in." />
      <Block eyebrow="Our principles" title="What we will and will not do">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {PRINCIPLES.map(([t, d], i) => <div key={t} className="card-premium p-6"><span className="num text-xs text-accent">{String(i + 1).padStart(2, "0")}</span><h3 className="mt-4 font-semibold tracking-tight">{t}</h3><p className="mt-2 text-sm leading-relaxed text-muted">{d}</p></div>)}
        </div>
      </Block>
      <Block eyebrow="Where we are" title="Status, plainly">
        <div className="grid gap-4 md:grid-cols-3 text-sm text-muted">
          <div className="card-premium p-5"><strong className="text-fg">Available now</strong><p className="mt-2">Market portal, strategy builders, WaveAI drafting, backtesting, paper trading, read-only Angel One linking, plans & billing.</p></div>
          <div className="card-premium p-5"><strong className="text-fg">Connecting</strong><p className="mt-2">Licensed Indian and global exchange data, licensed market news and the economic calendar.</p></div>
          <div className="card-premium p-5"><strong className="text-fg">After approval</strong><p className="mt-2">Live order execution, subject to the SEBI retail algo framework, exchange approval, broker empanelment and eligibility.</p></div>
        </div>
        <div className="mt-8 flex flex-wrap items-center gap-4">
          <Link href="/platform" className="btn-primary h-11 px-5">Explore the platform <ArrowRight size={15} /></Link>
          <a href="tel:+919019088160" className="num inline-flex items-center gap-2 text-sm text-fg hover:text-accent"><Phone size={14} className="text-accent" /> +91 901 908 8160</a>
        </div>
      </Block>
    </PageShell>
  );
}
