"use client";
import dynamic from "next/dynamic";
import { memo, useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  CandlestickChart, Check, ChevronDown, LineChart, Maximize2, Minimize2, RefreshCw, RotateCcw, Search, Star, ZoomIn, ZoomOut,
} from "lucide-react";
import { cn } from "@/lib/format";
import {
  fmtChange, fmtPct, fmtPrice, fmtVolume, provenance, STATE_LABEL, useLiveBars, useMarketFetch, useMarketSubscription, useQuote,
  type BarsResponse, type CatalogItem,
} from "@/lib/market";
import { AwaitingFeed, ConnectionNotice, FlashNumber, Skeleton, SourceLine, StatusBadge } from "./Status";
import type { ChartHandle, Hover, Overlay } from "./PriceChart";
import { SPEC } from "./PriceChart";

const PriceChart = dynamic(() => import("./PriceChart").then((m) => m.PriceChart), { ssr: false, loading: () => <Skeleton className="h-full w-full" /> });

const TFS = [["1m", "1m"], ["3m", "3m"], ["5m", "5m"], ["15m", "15m"], ["30m", "30m"], ["1h", "1H"], ["4h", "4H"], ["1d", "D"], ["1w", "W"]] as const;
const TF_SEC: Record<string, number> = { "1m": 60, "3m": 180, "5m": 300, "15m": 900, "30m": 1800, "1h": 3600, "4h": 14400, "1d": 86400, "1w": 604800 };
const REFRESH: Record<string, number> = { "1m": 30000, "3m": 45000, "5m": 60000, "15m": 90000, "30m": 120000, "1h": 180000, "4h": 300000, "1d": 600000, "1w": 1800000 };
const VENUE_LABEL: Record<string, string> = { "": "Best available", COINBASE: "Coinbase", KRAKEN: "Kraken" };
const OVERLAYS: { k: Overlay; label: string; swatch: string }[] = [
  { k: "volume", label: "Volume", swatch: "bg-accent/50" }, { k: "ema", label: "EMA 20", swatch: "bg-[#f5b84b]" }, { k: "sma", label: "SMA 50", swatch: "bg-accent2" },
  { k: "vwap", label: "VWAP", swatch: "bg-[#c084fc]" }, { k: "bb", label: "Bollinger 20,2", swatch: "bg-slate-400" }, { k: "supertrend", label: "Supertrend 10,3", swatch: "bg-up" },
  { k: "rsi", label: "RSI 14", swatch: "bg-accent" }, { k: "macd", label: "MACD 12,26,9", swatch: "bg-accent2" },
];
const WL_KEY = "tw.watchlist";
const GROUP_LABEL: Record<string, string> = { india: "India", us: "United States", europe: "Europe", asia: "Asia", fx: "Forex", crypto: "Crypto", commodity: "Commodities" };

function useWatchlist() {
  const [list, setList] = useState<string[]>([]);
  useEffect(() => { try { setList(JSON.parse(localStorage.getItem(WL_KEY) || "[]")); } catch { /* ignore */ } }, []);
  const toggle = useCallback((id: string) => setList((l) => {
    const n = l.includes(id) ? l.filter((x) => x !== id) : [...l, id].slice(-12);
    try { localStorage.setItem(WL_KEY, JSON.stringify(n)); } catch { /* ignore */ }
    return n;
  }), []);
  return { list, toggle };
}

const LiveHeader = memo(function LiveHeader({ id, fallbackName, decimals }: { id: string; fallbackName: string; decimals: number }) {
  const q = useQuote(id);
  const up = (q?.change ?? 0) > 0, down = (q?.change ?? 0) < 0;
  return (
    <div className="flex flex-wrap items-end gap-x-4 gap-y-1">
      <div>
        <div className="text-[11px] uppercase tracking-[0.14em] text-subtle">{q?.name ?? fallbackName}</div>
        <div className="mt-1 flex items-baseline gap-3">
          {q && q.price !== null ? (
            <>
              <FlashNumber value={q.price} text={fmtPrice(q.price, q.decimals ?? decimals)} className="text-3xl font-semibold tracking-tight text-fg md:text-[34px]" />
              <span className={cn("num text-sm font-medium", up && "text-up", down && "text-down", !up && !down && "text-muted")}>
                {fmtChange(q.change, q.decimals)} ({fmtPct(q.change_pct)})
              </span>
              {q.change_basis && <span className="text-[11px] text-subtle">{q.change_basis}</span>}
            </>
          ) : q ? <span className="text-sm text-subtle">{q.status === "offline" ? "Source unreachable" : "No price: awaiting licensed feed"}</span> : <Skeleton className="h-9 w-48" />}
        </div>
      </div>
      {q?.market && <span title={provenance(q)} className="mb-1 rounded-full border border-line px-2 py-0.5 text-[10px] uppercase tracking-wider text-muted">{q.exchange_name ?? q.exchange} · {STATE_LABEL[q.market.state] ?? q.market.state}</span>}
      {q && <StatusBadge status={q.status} className="mb-1" />}
    </div>
  );
});

const WatchChip = memo(function WatchChip({ id, active, onPick }: { id: string; active: boolean; onPick: (id: string) => void }) {
  const q = useQuote(id);
  return (
    <button onClick={() => onPick(id)} className={cn("flex shrink-0 items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs transition", active ? "border-accent/60 bg-accent/10" : "border-line/70 hover:border-accent/40")}>
      <span className="font-medium">{q?.short ?? id}</span>
      {q && q.price !== null ? <span className={cn("num", (q.change ?? 0) >= 0 ? "text-up" : "text-down")}>{fmtPct(q.change_pct)}</span> : <span className="text-subtle">—</span>}
    </button>
  );
});

export function MarketsInMotion({ defaultId, height = 460, className }: { defaultId?: string; height?: number; className?: string }) {
  const cat = useMarketFetch<{ instruments: CatalogItem[] }>("/market/catalog");
  const instruments = useMemo(() => cat.data?.instruments ?? [], [cat.data]);
  const [id, setId] = useState<string | null>(defaultId ?? null);
  const [reason, setReason] = useState<string | null>(null);
  const [tf, setTf] = useState("15m");
  const [venue, setVenue] = useState("");
  const [mode, setMode] = useState<"candles" | "line">("candles");
  const [overlays, setOverlays] = useState<Set<Overlay>>(() => new Set<Overlay>(["volume", "ema", "vwap"]));
  const [hover, setHover] = useState<Hover | null>(null);
  const [full, setFull] = useState(false);
  const [menu, setMenu] = useState<"search" | "ind" | null>(null);
  const [query, setQuery] = useState("");
  const wrap = useRef<HTMLDivElement>(null);
  const chartRef = useRef<ChartHandle>(null);
  const wl = useWatchlist();

  // default instrument: NIFTY 50 when a licensed feed is configured, otherwise live BTC/USD (and say why)
  useEffect(() => {
    if (id || !cat.data) return;
    const nifty = instruments.find((i) => i.id === "NIFTY50");
    if (nifty?.feed) setId("NIFTY50");
    else { setId("BTCUSD"); setReason("NIFTY 50 needs a permitted NSE feed, which is not connected yet, so the chart opens on live BTC/USD."); }
  }, [cat.data, id, instruments]);

  const current = instruments.find((i) => i.id === id);
  const tfOk = useCallback((k: string) => !current || !current.timeframes || current.timeframes.length === 0 || current.timeframes.includes(k), [current]);
  useEffect(() => {
    if (current?.timeframes?.length && !current.timeframes.includes(tf)) setTf(current.timeframes.includes("1d") ? "1d" : current.timeframes[0]);
  }, [current, tf]);
  useEffect(() => { if (!current?.venues?.includes(venue)) setVenue(""); }, [current, venue]);
  // the id actually charted: "BTCUSD" (best available exchange) or "BTCUSD@KRAKEN" (one exchange only)
  const sid = id ? (venue ? `${id}@${venue}` : id) : null;
  useMarketSubscription(useMemo(() => [...new Set([...(sid ? [sid] : []), ...wl.list])], [sid, wl.list]));

  const specs = useMemo(() => [...overlays].filter((o) => o !== "volume").map((o) => SPEC[o as Exclude<Overlay, "volume">]).join(","), [overlays]);
  const bars = useMarketFetch<BarsResponse>(sid ? `/market/bars?id=${encodeURIComponent(sid)}&tf=${tf}&limit=300&indicators=${encodeURIComponent(specs)}` : null, REFRESH[tf]);
  const data = bars.data && bars.data.id === sid && bars.data.tf === tf ? bars.data : null;

  // Live updates move the last candle between REST refreshes, but only from the SAME exchange as the loaded bars:
  // prices from two exchanges are never mixed into one chart. If the stream switched exchange, reload the bars.
  const q = useQuote(sid ?? "");
  useEffect(() => {
    if (!q || q.price == null || !q.as_of || !data?.bars.length || q.status !== "live") return;
    if (data.provider && q.provider && q.provider !== data.provider) return;   // other exchange: wait for the next REST refresh
    chartRef.current?.tick(q.price, Math.floor(q.as_of), TF_SEC[tf]);
  }, [q, data, tf]);
  useLiveBars(sid, useCallback((b) => {
    if (!data?.bars.length || data.status !== "live") return;
    if (data.provider && b.provider !== data.provider) return;
    chartRef.current?.bar(b, TF_SEC[tf]);
  }, [data, tf]));

  useEffect(() => {
    const onFs = () => setFull(document.fullscreenElement === wrap.current);
    document.addEventListener("fullscreenchange", onFs);
    return () => document.removeEventListener("fullscreenchange", onFs);
  }, []);
  const toggleFull = () => { if (document.fullscreenElement) document.exitFullscreen(); else wrap.current?.requestFullscreen?.(); };
  const toggleOverlay = (k: Overlay) => setOverlays((s) => { const n = new Set(s); if (n.has(k)) n.delete(k); else n.add(k); return n; });
  const pick = useCallback((x: string) => { setId(x); setReason(null); setMenu(null); setQuery(""); setHover(null); }, []);

  const tz = data?.market?.tz && data.market.tz !== "UTC" ? data.market.tz : Intl.DateTimeFormat().resolvedOptions().timeZone;
  const chartH = full ? (typeof window !== "undefined" ? window.innerHeight - 220 : 700) : height;
  const filtered = instruments.filter((i) => !query || `${i.name} ${i.short} ${i.id}`.toLowerCase().includes(query.toLowerCase()));
  const dec = data?.decimals ?? current?.decimals ?? 2;

  return (
    <div ref={wrap} className={cn("card-premium overflow-hidden", full && "!rounded-none bg-bg p-4", className)}>
      <div className="glow-ring" aria-hidden />
      {/* toolbar */}
      <div className="relative flex flex-wrap items-center gap-2 border-b border-line/60 px-3 py-2.5 md:px-4">
        <div className="relative">
          <button onClick={() => setMenu(menu === "search" ? null : "search")} aria-expanded={menu === "search"} aria-haspopup="listbox"
            className="flex h-9 items-center gap-2 rounded-lg border border-line bg-bg/50 px-3 text-sm font-medium hover:border-accent/50">
            <Search size={14} className="text-subtle" /> {current?.short ?? "Instrument"} <ChevronDown size={14} className="text-subtle" />
          </button>
          {menu === "search" && (
            <div className="absolute left-0 top-11 z-30 w-[min(92vw,360px)] animate-fade-up rounded-xl border border-line bg-surface p-2 shadow-2xl">
              <input autoFocus value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search instruments…" className="input h-9" aria-label="Search instruments"
                onKeyDown={(e) => { if (e.key === "Escape") setMenu(null); if (e.key === "Enter" && filtered[0]) pick(filtered[0].id); }} />
              <ul role="listbox" className="mt-2 max-h-80 overflow-auto">
                {Object.entries(GROUP_LABEL).map(([g, label]) => {
                  const items = filtered.filter((i) => i.group === g);
                  if (!items.length) return null;
                  return (
                    <li key={g}>
                      <div className="label px-2 pb-1 pt-2">{label}</div>
                      <ul>{items.map((i) => (
                        <li key={i.id}>
                          <button role="option" aria-selected={i.id === id} onClick={() => pick(i.id)} className="flex w-full items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-raised">
                            <span className="min-w-0"><span className="font-medium">{i.short}</span> <span className="truncate text-xs text-subtle">{i.name}</span></span>
                            <StatusBadge status={i.status} compact />
                          </button>
                        </li>
                      ))}</ul>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}
        </div>
        {id && (
          <button onClick={() => wl.toggle(id)} aria-pressed={wl.list.includes(id)} title={wl.list.includes(id) ? "Remove from watchlist" : "Add to watchlist"}
            className="grid h-9 w-9 place-items-center rounded-lg border border-line hover:border-accent/50">
            <Star size={15} className={wl.list.includes(id) ? "fill-warn text-warn" : "text-subtle"} />
          </button>
        )}
        <div role="radiogroup" aria-label="Timeframe" className="flex items-center rounded-lg border border-line bg-bg/40 p-0.5">
          {TFS.map(([k, l]) => (
            <button key={k} role="radio" aria-checked={tf === k} onClick={() => setTf(k)} disabled={!tfOk(k)}
              title={tfOk(k) ? undefined : "Not available from this instrument's permitted source"}
              className={cn("num h-8 rounded-md px-2 text-xs transition disabled:cursor-not-allowed disabled:opacity-30", tf === k ? "tab-active" : "text-muted hover:text-fg")}>{l}</button>
          ))}
        </div>
        {current?.venues && current.venues.length > 0 && (
          <label className="flex h-9 items-center gap-1.5 rounded-lg border border-line bg-bg/40 px-2 text-xs text-muted">
            <span className="hidden sm:inline">Exchange</span>
            <select value={venue} onChange={(e) => setVenue(e.target.value)} aria-label="Exchange" className="bg-transparent text-fg outline-none">
              {["", ...current.venues].map((v) => <option key={v} value={v}>{VENUE_LABEL[v] ?? v}</option>)}
            </select>
          </label>
        )}
        <div className="flex items-center rounded-lg border border-line bg-bg/40 p-0.5">
          <button aria-pressed={mode === "candles"} onClick={() => setMode("candles")} title="Candlesticks" className={cn("grid h-8 w-8 place-items-center rounded-md", mode === "candles" ? "tab-active" : "text-muted")}><CandlestickChart size={15} /></button>
          <button aria-pressed={mode === "line"} onClick={() => setMode("line")} title="Line" className={cn("grid h-8 w-8 place-items-center rounded-md", mode === "line" ? "tab-active" : "text-muted")}><LineChart size={15} /></button>
        </div>
        <div className="relative">
          <button onClick={() => setMenu(menu === "ind" ? null : "ind")} aria-expanded={menu === "ind"} className="flex h-9 items-center gap-1.5 rounded-lg border border-line px-3 text-xs font-medium text-muted hover:text-fg">
            Indicators <span className="num rounded bg-raised px-1">{overlays.size}</span> <ChevronDown size={13} />
          </button>
          {menu === "ind" && (
            <div className="absolute left-0 top-11 z-30 w-56 animate-fade-up rounded-xl border border-line bg-surface p-1.5 shadow-2xl">
              {OVERLAYS.map((o) => (
                <button key={o.k} onClick={() => toggleOverlay(o.k)} role="menuitemcheckbox" aria-checked={overlays.has(o.k)} className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-raised">
                  <span className={cn("h-2 w-2 rounded-full", o.swatch)} /> <span className="flex-1 text-left">{o.label}</span> {overlays.has(o.k) && <Check size={14} className="text-accent" />}
                </button>
              ))}
            </div>
          )}
        </div>
        <div className="ml-auto flex items-center gap-1">
          {[[ZoomIn, "Zoom in", () => chartRef.current?.zoom(1)], [ZoomOut, "Zoom out", () => chartRef.current?.zoom(-1)], [RotateCcw, "Reset view", () => chartRef.current?.reset()],
            [RefreshCw, "Refresh", () => bars.reload()], [full ? Minimize2 : Maximize2, full ? "Exit full screen" : "Full screen", toggleFull]].map(([I, label, fn]) => {
            const Icon = I as typeof ZoomIn;
            return <button key={label as string} onClick={fn as () => void} title={label as string} aria-label={label as string} className="grid h-9 w-9 place-items-center rounded-lg text-subtle transition hover:bg-raised hover:text-fg"><Icon size={15} className={label === "Refresh" && bars.loading ? "animate-spin" : ""} /></button>;
          })}
        </div>
      </div>

      {/* quote header */}
      <div className="relative flex flex-wrap items-start justify-between gap-3 px-4 pt-4 md:px-5">
        {sid ? <LiveHeader id={sid} fallbackName={current?.name ?? sid} decimals={dec} /> : <Skeleton className="h-14 w-64" />}
        <div className="num grid grid-cols-5 gap-3 text-[11px] text-subtle" aria-live="off">
          {hover ? (["o", "h", "l", "c"] as const).map((k) => <div key={k}><div className="uppercase">{k}</div><div className="text-fg">{fmtPrice(hover[k], dec)}</div></div>).concat(<div key="v"><div>VOL</div><div className="text-fg">{fmtVolume(hover.v)}</div></div>)
            : <div className="col-span-5 text-right">Hover the chart for OHLC</div>}
        </div>
      </div>
      {(reason || data?.note) && <p className="relative px-4 pt-2 text-xs text-muted md:px-5">{reason ?? data?.note}</p>}

      {/* chart */}
      <div className="relative px-1 pb-1 pt-2 md:px-2" style={{ height: chartH + 8 }}>
        {data && data.bars.length ? (
          <PriceChart ref={chartRef} data={data} mode={mode} overlays={overlays} tz={tz} height={chartH} onHover={setHover} />
        ) : data && data.status === "awaiting_feed" ? (
          <div className="grid h-full place-items-center p-6"><AwaitingFeed className="max-w-md" title={data.note?.includes("timeframe") ? "Timeframe not available" : "AWAITING FEED"}>{data.note} No chart is drawn without real data. Try another instrument or timeframe.</AwaitingFeed></div>
        ) : bars.error && !data ? (
          <div className="grid h-full place-items-center p-6"><ConnectionNotice className="max-w-lg" /></div>
        ) : (
          <div className="h-full p-3"><Skeleton className="h-full w-full" /></div>
        )}
      </div>

      {/* footer */}
      <div className="relative flex flex-wrap items-center justify-between gap-3 border-t border-line/60 px-4 py-2.5 md:px-5">
        <SourceLine status={data?.status ?? "connecting"} source={data?.source ?? null} url={data?.source_url} asOf={data?.as_of ?? null}
          exchange={data?.venue ?? current?.exchange_name ?? null} id={sid}
          extra={<span className="text-subtle">· times in {tz.replace(/_/g, " ")}{data?.market?.name ? ` · ${data.market.name}` : ""}</span>} />
        <span className="text-[10px] text-subtle">Charting: <a className="underline underline-offset-2 hover:text-fg" href="https://www.tradingview.com/lightweight-charts/" target="_blank" rel="noopener noreferrer">TradingView Lightweight Charts™</a> · indicators computed by TradingWave from the source bars</span>
      </div>
      {wl.list.length > 0 && (
        <div className="relative flex items-center gap-2 overflow-x-auto border-t border-line/60 px-4 py-2.5 scrollbar-none md:px-5">
          <span className="label shrink-0">Watchlist</span>
          {wl.list.map((w) => <WatchChip key={w} id={w} active={w === id} onPick={pick} />)}
          <span className="shrink-0 text-[10px] text-subtle">saved on this device</span>
        </div>
      )}
    </div>
  );
}
