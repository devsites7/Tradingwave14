"use client";
import { memo, useMemo } from "react";
import { Bitcoin, Building2, Euro, Gem, Globe2, Landmark, MountainSnow } from "lucide-react";
import { cn } from "@/lib/format";
import { fmtChange, fmtPct, fmtPrice, provenance, STATE_LABEL, useMarketFetch, useMarketSubscription, useQuote, type CatalogItem } from "@/lib/market";
import { useSessions, SessionChip } from "./Sessions";
import { Sparkline } from "./Sparkline";
import { FlashNumber, StatusBadge } from "./Status";

export const REGIONS: { key: string; title: string; sub: string; icon: typeof Globe2; ids: string[]; exchanges: string[] }[] = [
  { key: "india", title: "India", sub: "NSE · BSE · NFO · MCX", icon: Landmark, ids: ["NIFTY50", "SENSEX", "BANKNIFTY", "NIFTYFIN", "NIFTYIT", "NIFTYMIDCAP"], exchanges: ["NSE", "BSE", "NFO", "MCX"] },
  { key: "commodity", title: "Commodities", sub: "MCX · global spot & futures", icon: Gem, ids: ["MCXGOLD", "MCXSILVER", "MCXCRUDE", "MCXNATURALGAS", "XAUUSD", "BRENT"], exchanges: ["MCX", "GLOBAL"] },
  { key: "us", title: "United States", sub: "NYSE · Nasdaq", icon: Building2, ids: ["NYA", "NDX", "SPX", "DJI"], exchanges: ["NYSE", "NASDAQ"] },
  { key: "europe", title: "Europe", sub: "LSE · Xetra · Euronext", icon: Euro, ids: ["FTSE", "DAX", "CAC", "STOXX600"], exchanges: ["LSE", "XETRA", "EURONEXT"] },
  { key: "asia", title: "Asia-Pacific", sub: "TSE · HKEX · SSE · KRX", icon: MountainSnow, ids: ["N225", "HSI", "SSEC", "KOSPI"], exchanges: ["TSE", "HKEX", "SSE", "KRX"] },
  { key: "fno", title: "India F&O", sub: "NFO futures & options", icon: Landmark, ids: ["NFO:NIFTY-FUT", "NFO:BANKNIFTY-FUT", "NFO:FINNIFTY-FUT", "NFO:NIFTY-OPT", "NFO:BANKNIFTY-OPT"], exchanges: ["NFO"] },
  { key: "stocks", title: "Global stocks", sub: "US · Europe · Asia", icon: Building2, ids: ["NASDAQ:AAPL", "NASDAQ:MSFT", "NASDAQ:NVDA", "XETRA:SAP", "EURONEXT:ASML", "TSE:7203"], exchanges: ["NASDAQ", "XETRA", "TSE"] },
  { key: "fx", title: "Forex", sub: "ECB daily reference rates", icon: Globe2, ids: ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDINR"], exchanges: ["FX"] },
  { key: "crypto", title: "Crypto", sub: "Spot · 24×7", icon: Bitcoin, ids: ["BTCUSD", "ETHUSD", "SOLUSD", "XRPUSD"], exchanges: ["CRYPTO"] },
];

const Row = memo(function Row({ id, feed, daily, onPick }: { id: string; feed: boolean; daily: boolean; onPick?: (id: string) => void }) {
  const q = useQuote(id);
  const has = q && q.price !== null;
  const up = (q?.change ?? 0) > 0, down = (q?.change ?? 0) < 0;
  return (
    <li>
      <button onClick={() => onPick?.(id)} disabled={!onPick} title={provenance(q)} className="group grid w-full grid-cols-[minmax(0,1fr)_auto] sm:grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-3 rounded-lg px-2 py-2 text-left transition enabled:hover:bg-raised/70">
        <span className="min-w-0">
          <span className="block truncate text-sm font-medium">{q?.short ?? id}</span>
          <span className="flex items-center gap-1.5 text-[10px] text-subtle">{q ? <StatusBadge status={q.status} className="!px-1.5 !py-0 !text-[9px]" /> : null}{q?.market && has ? STATE_LABEL[q.market.state] ?? q.market.state : null}</span>
        </span>
        <span className="hidden sm:block"><Sparkline id={id} enabled={feed} daily={daily} decimals={q?.decimals} /></span>
        <span className="w-28 text-right">
          {has ? (
            <>
              <FlashNumber value={q.price} text={fmtPrice(q.price, q.decimals)} className="block text-sm text-fg" />
              <span className={cn("num block text-[11px]", up && "text-up", down && "text-down", !up && !down && "text-muted")}>{fmtChange(q.change, q.decimals)} · {fmtPct(q.change_pct)}</span>
            </>
          ) : <span className="text-[11px] text-subtle">{q?.status === "offline" ? "OFFLINE" : "AWAITING FEED"}</span>}
        </span>
      </button>
    </li>
  );
});

export function GlobalOverview({ only, onPick }: { only?: string[]; onPick?: (id: string) => void }) {
  const cat = useMarketFetch<{ instruments: CatalogItem[] }>("/market/catalog");
  const feeds = useMemo(() => new Map((cat.data?.instruments ?? []).map((i) => [i.id, i])), [cat.data]);
  const regions = REGIONS.filter((r) => !only || only.includes(r.key));
  useMarketSubscription(regions.flatMap((r) => r.ids));
  const sessions = useSessions();
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {regions.map((r) => {
        const ex = (sessions.data?.exchanges ?? []).filter((s) => r.exchanges.includes(s.id));
        return (
          <article key={r.key} className="card-premium hoverable p-4">
            <header className="flex items-start justify-between gap-3 px-2">
              <div className="flex items-center gap-3">
                <span className="grid h-9 w-9 place-items-center rounded-xl border border-line bg-raised/70 text-accent"><r.icon size={17} /></span>
                <div><h3 className="text-sm font-semibold tracking-tight">{r.title}</h3><p className="text-[11px] text-subtle">{r.sub}</p></div>
              </div>
            </header>
            <div className="mt-3 flex flex-wrap gap-1.5 px-2">{ex.map((s) => <SessionChip key={s.id} s={s} />)}</div>
            <ul className="mt-3 divide-y divide-line/40">
              {r.ids.map((id) => {
                const f = feeds.get(id);
                return <Row key={id} id={id} feed={!!f?.feed} daily={!!f?.sources[0]?.includes("ECB")} onPick={onPick} />;
              })}
            </ul>
          </article>
        );
      })}
    </div>
  );
}
