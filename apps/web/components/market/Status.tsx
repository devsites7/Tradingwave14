"use client";
import { memo, useEffect, useRef, useState } from "react";
import { Loader2, PlugZap, RefreshCw, WifiOff } from "lucide-react";
import { cn } from "@/lib/format";
import { ago, retryConnection, useConnection, type FeedStatus } from "@/lib/market";

const STYLE: Record<FeedStatus, { label: string; cls: string; dot: string; title: string }> = {
  live: { label: "Live", cls: "border-up/40 text-up bg-up/10", dot: "bg-up animate-pulse-dot", title: "Real-time data from the named source" },
  delayed: { label: "Delayed", cls: "border-accent2/40 text-accent2 bg-accent2/10", dot: "bg-accent2", title: "The source publishes this with a delay" },
  daily_reference: { label: "Daily reference", cls: "border-accent2/40 text-accent2 bg-accent2/10", dot: "bg-accent2", title: "Official once-a-day reference rate (delayed). Not a live or tradable price" },
  market_closed: { label: "Market closed", cls: "border-line text-muted bg-raised/60", dot: "bg-muted", title: "Last value printed; the market is closed now" },
  stale: { label: "Stale", cls: "border-warn/40 text-warn bg-warn/10", dot: "bg-warn", title: "Real value, older than expected for an open market" },
  awaiting_feed: { label: "Awaiting feed", cls: "border-line text-subtle bg-raised/60", dot: "bg-subtle", title: "No permitted feed is configured yet: no number is shown" },
  offline: { label: "Offline", cls: "border-down/40 text-down bg-down/10", dot: "bg-down", title: "The source is unreachable right now" },
  illustrative: { label: "Illustrative", cls: "border-line text-muted bg-raised/60", dot: "bg-muted", title: "Decorative animation, not market data" },
  connecting: { label: "Connecting", cls: "border-line text-muted bg-raised/60", dot: "bg-muted animate-pulse", title: "Connecting to the market data service" },
};

export const StatusBadge = memo(function StatusBadge({ status, className, compact }: { status: FeedStatus; className?: string; compact?: boolean }) {
  const s = STYLE[status] ?? STYLE.offline;
  return (
    <span title={s.title} className={cn("inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em]", s.cls, className)}>
      <span className={cn("h-1.5 w-1.5 rounded-full", s.dot)} aria-hidden />
      {!compact && s.label}
      {compact && <span className="sr-only">{s.label}</span>}
    </span>
  );
});

/** "Source · updated 12s ago" line. Re-renders itself every 5 s only. */
export function SourceLine({ source, url, asOf, status, extra, className, exchange, id }: { source: string | null; url?: string | null; asOf: number | null; status: FeedStatus; extra?: React.ReactNode; className?: string; exchange?: string | null; id?: string | null }) {
  const [, tick] = useState(0);
  useEffect(() => { const t = setInterval(() => tick((n) => n + 1), 5000); return () => clearInterval(t); }, []);
  return (
    <div className={cn("flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-subtle", className)}>
      <StatusBadge status={status} />
      {source ? (
        <span>Source: {url ? <a href={url} target="_blank" rel="noopener noreferrer" className="underline decoration-line underline-offset-2 hover:text-fg">{source}</a> : source}</span>
      ) : status === "awaiting_feed" ? <span>No permitted source configured</span> : null}
      {exchange ? <span>· Exchange: {exchange}</span> : null}
      {asOf ? <span className="num" title={new Date(asOf * 1000).toISOString()}>· updated {ago(asOf)}</span> : null}
      {id ? <span className="num">· {id}</span> : null}
      {extra}
    </div>
  );
}

/** Animated price: flashes green/red on change. Only this span re-renders on a tick. */
export const FlashNumber = memo(function FlashNumber({ value, text, className }: { value: number | null; text: string; className?: string }) {
  const prev = useRef<number | null>(value);
  const [flash, setFlash] = useState<"up" | "down" | null>(null);
  useEffect(() => {
    if (value !== null && prev.current !== null && value !== prev.current) {
      setFlash(value > prev.current ? "up" : "down");
      const t = setTimeout(() => setFlash(null), 700);
      prev.current = value;
      return () => clearTimeout(t);
    }
    prev.current = value;
  }, [value]);
  return <span className={cn("num rounded-[4px] transition-colors duration-700", flash === "up" && "bg-up/20 text-up", flash === "down" && "bg-down/20 text-down", className)}>{text}</span>;
});

export function Skeleton({ className }: { className?: string }) {
  return <span aria-hidden className={cn("relative block overflow-hidden rounded-md bg-raised/80", className)}><span className="absolute inset-0 -translate-x-full animate-shimmer bg-gradient-to-r from-transparent via-white/[0.06] to-transparent" /></span>;
}

export function AwaitingFeed({ title = "Awaiting licensed feed", children, className }: { title?: string; children?: React.ReactNode; className?: string }) {
  return (
    <div className={cn("relative overflow-hidden rounded-xl border border-dashed border-line/80 bg-bg/40 p-5", className)}>
      <div className="pointer-events-none absolute inset-0 opacity-60 [background:repeating-linear-gradient(135deg,transparent_0_10px,rgb(var(--line)/0.25)_10px_11px)]" aria-hidden />
      <div className="relative flex items-start gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-line bg-surface text-subtle"><PlugZap size={16} /></span>
        <div>
          <div className="text-sm font-medium text-fg">{title}</div>
          {children && <div className="mt-1 text-xs leading-relaxed text-muted">{children}</div>}
        </div>
      </div>
    </div>
  );
}

/** Shown while the API is waking up or unreachable. Never replaced by placeholder numbers. */
export function ConnectionNotice({ className }: { className?: string }) {
  const c = useConnection();
  if (c === "online") return null;
  const waking = c === "waking" || c === "connecting";
  return (
    <div role="status" className={cn("flex flex-wrap items-center gap-2 rounded-xl border px-3 py-2 text-xs", waking ? "border-line bg-surface/70 text-muted" : "border-down/30 bg-down/10 text-fg", className)}>
      {waking ? <Loader2 size={13} className="animate-spin" /> : <WifiOff size={13} className="text-down" />}
      <span>{waking ? "Connecting to the TradingWave market data service… the server may take up to a minute to wake." : "Market data service is unreachable. No prices are shown until it is back."}</span>
      {!waking && <button onClick={retryConnection} className="ml-auto inline-flex items-center gap-1 rounded-md border border-line px-2 py-0.5 hover:border-accent/60"><RefreshCw size={11} /> Retry</button>}
    </div>
  );
}
