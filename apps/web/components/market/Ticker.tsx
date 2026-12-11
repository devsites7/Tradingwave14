"use client";
import { memo, useMemo } from "react";
import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { cn } from "@/lib/format";
import { fmtChange, fmtPct, fmtPrice, STATE_LABEL, useMarketFetch, useMarketSubscription, useQuote, type CatalogItem, type FeedStatus } from "@/lib/market";
import { FlashNumber, StatusBadge } from "./Status";

export const TICKER_GROUPS: { label: string; ids: string[] }[] = [
  { label: "India", ids: ["NIFTY50", "BANKNIFTY", "SENSEX", "NIFTYIT", "NIFTYFIN", "USDINR", "MCXGOLD", "MCXSILVER", "MCXCRUDE"] },
  { label: "Global", ids: ["SPX", "NDX", "DJI", "FTSE", "DAX", "N225", "HSI"] },
  { label: "Crypto", ids: ["BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD"] },
];
const ALL = TICKER_GROUPS.flatMap((g) => g.ids);
const FALLBACK_NAMES: Record<string, string> = {
  NIFTY50: "NIFTY 50", BANKNIFTY: "BANK NIFTY", SENSEX: "SENSEX", NIFTYIT: "NIFTY IT", NIFTYFIN: "NIFTY FIN", USDINR: "USD/INR", MCXGOLD: "MCX GOLD",
  MCXSILVER: "MCX SILVER", MCXCRUDE: "CRUDE OIL", SPX: "S&P 500", NDX: "NASDAQ", DJI: "DOW JONES", FTSE: "FTSE 100", DAX: "DAX", N225: "NIKKEI 225",
  HSI: "HANG SENG", BTCUSD: "BTC/USD", ETHUSD: "ETH/USD", SOLUSD: "SOL/USD", XRPUSD: "XRP/USD",
};

const TickerItem = memo(function TickerItem({ id }: { id: string }) {
  const q = useQuote(id);
  const up = (q?.change ?? 0) > 0, down = (q?.change ?? 0) < 0;
  const has = q && q.price !== null;
  return (
    <li className="flex shrink-0 items-center gap-2.5 px-5 py-2.5" title={q ? `${q.name} · ${q.source ?? "no licensed source"}${q.market ? ` · ${STATE_LABEL[q.market.state] ?? q.market.state}` : ""}` : undefined}>
      <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-muted">{q?.short ?? FALLBACK_NAMES[id] ?? id}</span>
      {has ? (
        <>
          <FlashNumber value={q.price} text={fmtPrice(q.price, q.decimals)} className="text-[13px] font-medium text-fg" />
          <span className={cn("num inline-flex items-center gap-0.5 text-[12px]", up && "text-up", down && "text-down", !up && !down && "text-muted")}>
            {up ? <ArrowUpRight size={12} aria-hidden /> : down ? <ArrowDownRight size={12} aria-hidden /> : null}
            {fmtChange(q.change, q.decimals)} <span className="opacity-80">({fmtPct(q.change_pct)})</span>
          </span>
          <StatusBadge status={q.status} compact className="!px-1 !py-1" />
        </>
      ) : (
        <span className="text-[11px] text-subtle">{q ? (q.status === "offline" ? "offline" : "awaiting feed") : "—"}</span>
      )}
      {q?.market && q.market.state !== "open" && has && <span className="text-[10px] uppercase tracking-wider text-subtle">{STATE_LABEL[q.market.state] ?? q.market.state}</span>}
    </li>
  );
});

function Strip({ hidden }: { hidden?: boolean }) {
  return (
    <ul className="flex shrink-0 items-center" aria-hidden={hidden || undefined}>
      {TICKER_GROUPS.map((g) => (
        <li key={g.label} className="flex items-center">
          <span className="ml-3 rounded-md border border-line/70 bg-raised/60 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.14em] text-accent">{g.label}</span>
          <ul className="flex items-center divide-x divide-line/50">{g.ids.map((id) => <TickerItem key={id} id={id} />)}</ul>
        </li>
      ))}
    </ul>
  );
}

export function MarketTicker() {
  useMarketSubscription(ALL);
  const dur = useMemo(() => `${ALL.length * 5.5}s`, []);
  return (
    <section aria-label="Market ticker" className="relative border-y border-line/60 bg-surface/70 backdrop-blur">
      <div className="marquee-mask overflow-hidden motion-reduce:overflow-x-auto">
        <div className="marquee-track flex w-max animate-marquee" style={{ ["--marquee-duration" as string]: dur }}>
          <Strip />
          <Strip hidden />
        </div>
      </div>
    </section>
  );
}

export function TickerLegend() {
  const { data } = useMarketFetch<{ instruments: CatalogItem[] }>("/market/catalog");
  if (!data) return null;
  const inTicker = data.instruments.filter((i) => ALL.includes(i.id));
  const groups: { status: FeedStatus; items: CatalogItem[] }[] = (["live", "delayed", "awaiting_feed"] as FeedStatus[])
    .map((status) => ({ status, items: inTicker.filter((i) => i.status === status) })).filter((g) => g.items.length);
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[11px] text-subtle">
      {groups.map((g) => (
        <span key={g.status} className="inline-flex items-center gap-1.5">
          <StatusBadge status={g.status} />
          <span>
            {g.status === "awaiting_feed"
              ? `${g.items.length} instruments (e.g. ${g.items.slice(0, 3).map((i) => i.short).join(", ")}) appear once a licensed feed is connected`
              : `${g.items.map((i) => i.short).join(", ")} · ${[...new Set(g.items.flatMap((i) => i.sources.slice(0, 1)))].join(", ")}`}
          </span>
        </span>
      ))}
      <span>Hover to pause.</span>
    </div>
  );
}
