"use client";
import { useState } from "react";
import { MarketsInMotion } from "./MarketsInMotion";
import { GlobalOverview } from "./Overview";
import { MoversScanner, MOVER_TABS } from "./Movers";
import { NewsGrid } from "./News";
import { EconomicCalendar } from "./EconomicCalendar";
import { SessionsBoard } from "./Sessions";
import { MarketTicker, TickerLegend } from "./Ticker";
import { ConnectionNotice } from "./Status";
import { Block } from "@/components/site/PageShell";
import { Lazy } from "@/components/site/Lazy";

export interface BoardProps {
  ticker?: boolean;
  chart?: { defaultId?: string; title?: string; sub?: string } | false;
  overview?: { only?: string[]; title?: string; sub?: string } | false;
  movers?: { tabs?: string[]; title?: string; sub?: string } | false;
  sessions?: { regions?: string[]; title?: string } | false;
  news?: { initial?: string; limit?: number; title?: string } | false;
  calendar?: boolean;
  children?: React.ReactNode;
}

export function MarketBoard({ ticker, chart, overview, movers, sessions, news, calendar, children }: BoardProps) {
  const [pick, setPick] = useState<{ id?: string; k: number }>({ id: chart ? chart.defaultId : undefined, k: 0 });
  const open = chart ? (id: string) => { setPick((p) => ({ id, k: p.k + 1 })); document.getElementById("chart")?.scrollIntoView({ behavior: "smooth" }); } : undefined;
  return (
    <>
      {ticker && (<><MarketTicker /><div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-5 py-3 md:px-8"><TickerLegend /></div></>)}
      <div className="mx-auto max-w-[1440px] px-5 pt-4 md:px-8"><ConnectionNotice /></div>
      {chart && <Block id="chart" eyebrow="Chart" title={chart.title ?? "Markets in Motion"} sub={chart.sub}><MarketsInMotion key={pick.k} defaultId={pick.id} /></Block>}
      {overview && <Block eyebrow="Overview" title={overview.title ?? "Market overview"} sub={overview.sub}><Lazy minHeight={500}><GlobalOverview only={overview.only} onPick={open} /></Lazy></Block>}
      {children}
      {movers && <Block eyebrow="Scanner" title={movers.title ?? "Top gainers & losers"} sub={movers.sub}><Lazy minHeight={480}><MoversScanner onPick={open} tabs={movers.tabs ? MOVER_TABS.filter((t) => movers.tabs!.includes(t.k)) : MOVER_TABS} /></Lazy></Block>}
      {sessions && <Block eyebrow="Sessions" title={sessions.title ?? "Exchange sessions"}><Lazy minHeight={300}><SessionsBoard regions={sessions.regions} /></Lazy></Block>}
      {news && <Block eyebrow="News" title={news.title ?? "Market news"}><Lazy minHeight={500}><NewsGrid initial={news.initial} limit={news.limit ?? 9} /></Lazy></Block>}
      {calendar && <Block eyebrow="Calendar" title="Economic calendar"><Lazy minHeight={400}><EconomicCalendar /></Lazy></Block>}
    </>
  );
}
