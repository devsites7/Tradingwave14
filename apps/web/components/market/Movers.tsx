"use client";
import { memo, useState } from "react";
import { cn } from "@/lib/format";
import { fmtChange, fmtPct, fmtPrice, fmtVolume, useMarketFetch, type MoverRow, type MoversResponse } from "@/lib/market";
import { AwaitingFeed, ConnectionNotice, FlashNumber, Skeleton, SourceLine } from "./Status";

export const MOVER_TABS: { k: string; label: string; market: string; kind: string }[] = [
  { k: "nse-g", label: "NSE Gainers", market: "nse", kind: "gainers" }, { k: "nse-l", label: "NSE Losers", market: "nse", kind: "losers" },
  { k: "bse-g", label: "BSE Gainers", market: "bse", kind: "gainers" }, { k: "bse-l", label: "BSE Losers", market: "bse", kind: "losers" },
  { k: "act", label: "Most Active", market: "nse", kind: "active" }, { k: "vol", label: "Highest Volume", market: "nse", kind: "volume" },
  { k: "volat", label: "Most Volatile", market: "nse", kind: "volatile" },
  { k: "cg", label: "Crypto Gainers", market: "crypto", kind: "gainers" }, { k: "cl", label: "Crypto Losers", market: "crypto", kind: "losers" },
];

const MRow = memo(function MRow({ r, i, onPick }: { r: MoverRow; i: number; onPick?: (id: string) => void }) {
  const up = (r.change ?? 0) > 0, down = (r.change ?? 0) < 0;
  return (
    <tr className="group transition hover:bg-raised/50">
      <td className="num w-8 text-subtle">{i + 1}</td>
      <td className="max-w-[14rem]"><span className="block truncate font-medium text-fg">{r.name}</span></td>
      <td>{onPick ? <button onClick={() => onPick(r.id)} className="num rounded-md border border-line/70 px-1.5 py-0.5 text-xs text-accent hover:border-accent/60" title="Open chart">{r.symbol}</button> : <span className="num text-xs">{r.symbol}</span>}</td>
      <td className="text-right"><FlashNumber value={r.price} text={fmtPrice(r.price, r.decimals)} className="text-fg" /></td>
      <td className={cn("num text-right", up && "text-up", down && "text-down")}>{fmtChange(r.change, r.decimals)}</td>
      <td className="text-right"><span className={cn("num inline-block min-w-[4.5rem] rounded-md px-1.5 py-0.5 text-right text-xs font-medium", up && "bg-up/10 text-up", down && "bg-down/10 text-down")}>{fmtPct(r.change_pct)}</span></td>
      <td className="num text-right text-muted">{fmtVolume(r.volume)}</td>
      <td className="num hidden text-right text-subtle lg:table-cell" title="Market cap requires a licensed fundamentals feed">—</td>
    </tr>
  );
});

export function MoversScanner({ onPick, tabs = MOVER_TABS, initial }: { onPick?: (id: string) => void; tabs?: typeof MOVER_TABS; initial?: string }) {
  const [tab, setTab] = useState(initial ?? tabs[0].k);
  const t = tabs.find((x) => x.k === tab) ?? tabs[0];
  const { data, error, loading } = useMarketFetch<MoversResponse>(`/market/movers?market=${t.market}&kind=${t.kind}&limit=10`, 30000);
  const fresh = data && data.market === t.market && data.kind === t.kind ? data : null;
  return (
    <div className="card-premium overflow-hidden">
      <div role="tablist" aria-label="Scanner" className="flex gap-1 overflow-x-auto border-b border-line/60 p-2 scrollbar-none">
        {tabs.map((x) => (
          <button key={x.k} role="tab" aria-selected={tab === x.k} onClick={() => setTab(x.k)}
            className={cn("shrink-0 rounded-lg px-3 py-1.5 text-xs font-medium transition", tab === x.k ? "tab-active" : "text-muted hover:text-fg")}>{x.label}</button>
        ))}
      </div>
      <div className="min-h-[420px] overflow-x-auto p-2">
        {!fresh && (loading || !error) ? (
          <div className="space-y-2 p-2">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-9 w-full" />)}</div>
        ) : !fresh ? (
          <div className="p-4"><ConnectionNotice /></div>
        ) : fresh.status === "awaiting_feed" ? (
          <div className="p-4">
            <AwaitingFeed>{fresh.note} Universe: {fresh.universe}.</AwaitingFeed>
            <table className="table-tw mt-4 opacity-40" aria-hidden><thead><tr><th>#</th><th>Company</th><th>Symbol</th><th className="text-right">LTP</th><th className="text-right">Change</th><th className="text-right">% Change</th><th className="text-right">Volume</th></tr></thead>
              <tbody>{Array.from({ length: 5 }).map((_, i) => <tr key={i}>{Array.from({ length: 7 }).map((__, j) => <td key={j}><Skeleton className="h-3 w-full" /></td>)}</tr>)}</tbody></table>
          </div>
        ) : (
          <table className="table-tw">
            <caption className="sr-only">{t.label}</caption>
            <thead><tr><th>#</th><th>Company</th><th>Symbol</th><th className="text-right">LTP</th><th className="text-right">Change</th><th className="text-right">% Change</th><th className="text-right">Volume</th><th className="hidden text-right lg:table-cell">Mkt cap</th></tr></thead>
            <tbody>
              {fresh.rows.length ? fresh.rows.map((r, i) => <MRow key={r.id} r={r} i={i} onPick={onPick} />) :
                <tr><td colSpan={8} className="py-10 text-center text-sm text-muted">{fresh.note}</td></tr>}
            </tbody>
          </table>
        )}
      </div>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line/60 px-4 py-2.5">
        <SourceLine status={fresh?.status ?? "connecting"} source={fresh?.source ?? null} asOf={fresh?.as_of ?? null} extra={fresh?.change_basis ? <span>· change {fresh.change_basis}</span> : null} />
        {fresh && <span className="text-[10px] text-subtle">Universe: {fresh.universe}{fresh.rows.length ? " · market cap needs a licensed fundamentals feed" : ""}</span>}
      </div>
    </div>
  );
}
