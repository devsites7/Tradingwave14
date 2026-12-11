"use client";
import { memo, useMemo, useState } from "react";
import { ArrowUpRight, Newspaper } from "lucide-react";
import { cn } from "@/lib/format";
import { ago, useMarketFetch, type NewsItem, type NewsResponse } from "@/lib/market";
import { AwaitingFeed, ConnectionNotice, Skeleton, SourceLine } from "./Status";

export const NEWS_FILTERS: { k: string; label: string; tags: string[] }[] = [
  { k: "all", label: "All", tags: [] }, { k: "india", label: "India", tags: ["india"] }, { k: "global", label: "Global", tags: ["global"] },
  { k: "stocks", label: "Stocks", tags: ["stocks"] }, { k: "commodities", label: "Commodities", tags: ["commodities"] }, { k: "forex", label: "Forex", tags: ["forex"] },
  { k: "crypto", label: "Crypto", tags: ["crypto"] }, { k: "economy", label: "Economy", tags: ["economy"] }, { k: "corporate", label: "Corporate", tags: ["corporate"] },
];
const TAG_LABEL: Record<string, string> = { "central-banks": "Central banks", regulators: "Regulators", economy: "Economy", stocks: "Stocks", corporate: "Corporate", forex: "Forex", crypto: "Crypto", global: "Global", india: "India" };

const Card = memo(function Card({ n, feature }: { n: NewsItem; feature?: boolean }) {
  const label = TAG_LABEL[n.tags.find((t) => t === "central-banks" || t === "regulators") ?? n.category] ?? n.category;
  return (
    <article className={cn("card-premium hoverable group flex flex-col overflow-hidden", feature && "md:col-span-2 md:row-span-2")}>
      {n.image ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={n.image} alt="" loading="lazy" className={cn("w-full object-cover", feature ? "h-56" : "h-32")} />
      ) : (
        <div className={cn("relative grid place-items-center overflow-hidden border-b border-line/50 bg-gradient-to-br from-raised to-surface", feature ? "h-40" : "h-20")} aria-hidden>
          <div className="grid-bg absolute inset-0 opacity-60" /><span className="relative text-[11px] font-semibold uppercase tracking-[0.2em] text-subtle">{n.source}</span>
        </div>
      )}
      <div className="flex flex-1 flex-col p-4">
        <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.12em]"><span className="text-accent">{label}</span><span className="text-subtle">· {ago(n.published_at)}</span></div>
        <h3 className={cn("mt-2 font-semibold leading-snug tracking-tight text-fg", feature ? "text-lg md:text-xl" : "text-sm")}>{n.title}</h3>
        {n.summary && <p className="mt-2 line-clamp-3 text-xs leading-relaxed text-muted">{n.summary}</p>}
        <div className="mt-auto flex items-center justify-between pt-4 text-[11px] text-subtle">
          <span className="truncate">{n.source} · <time dateTime={new Date(n.published_at * 1000).toISOString()}>{new Date(n.published_at * 1000).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" })} IST</time></span>
          <a href={n.url} target="_blank" rel="noopener noreferrer" className="inline-flex shrink-0 items-center gap-1 font-medium text-accent hover:underline">Read at source <ArrowUpRight size={12} /><span className="sr-only"> (opens {n.source})</span></a>
        </div>
      </div>
    </article>
  );
});

export function NewsGrid({ limit = 9, initial = "all", showFilters = true }: { limit?: number; initial?: string; showFilters?: boolean }) {
  const [f, setF] = useState(initial);
  const { data, error, loading } = useMarketFetch<NewsResponse>(`/news?limit=100`, 600000);
  const filter = NEWS_FILTERS.find((x) => x.k === f) ?? NEWS_FILTERS[0];
  const items = useMemo(() => (data?.items ?? []).filter((n) => !filter.tags.length || filter.tags.some((t) => n.tags.includes(t))).slice(0, limit), [data, filter, limit]);
  return (
    <div>
      {showFilters && (
        <div role="tablist" aria-label="News filters" className="flex gap-1.5 overflow-x-auto pb-1 scrollbar-none">
          {NEWS_FILTERS.map((x) => (
            <button key={x.k} role="tab" aria-selected={f === x.k} onClick={() => setF(x.k)}
              className={cn("shrink-0 rounded-full border px-3.5 py-1.5 text-xs font-medium transition", f === x.k ? "border-accent/60 bg-accent/10 text-fg" : "border-line text-muted hover:border-accent/40 hover:text-fg")}>{x.label}</button>
          ))}
        </div>
      )}
      <div className="mt-5">
        {!data && loading ? (
          <div className="grid gap-4 md:grid-cols-3">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-48 w-full rounded-2xl" />)}</div>
        ) : !data && error ? <ConnectionNotice /> : items.length ? (
          <div className="grid auto-rows-auto gap-4 md:grid-cols-3">{items.map((n, i) => <Card key={n.id} n={n} feature={i === 0 && f === "all"} />)}</div>
        ) : (
          <AwaitingFeed title={data?.licensed_feed ? "No headlines in this category right now" : "Awaiting licensed news feed for this category"}>
            {data?.licensed_feed ? "Try another filter." : "Headlines in this category come from a licensed market-news provider, which is not connected yet. Official releases from the Federal Reserve, ECB and SEC appear under Global, Economy, Stocks and Corporate."}
          </AwaitingFeed>
        )}
      </div>
      {data && (
        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <SourceLine status={data.licensed_feed ? "delayed" : (data.status === "ok" ? "delayed" : "offline")} source={data.feeds.filter((x) => x.ok).map((x) => x.publisher).join(", ") + (data.licensed_feed ? ", Finnhub" : "")} asOf={data.as_of} />
          <p className="flex items-center gap-1.5 text-[10px] text-subtle"><Newspaper size={11} /> Headlines and links only; articles stay with their publishers. Deduplicated, refreshed every 10 minutes.</p>
        </div>
      )}
      {data?.note && <p className="mt-2 text-[11px] text-subtle">{data.note}</p>}
    </div>
  );
}
