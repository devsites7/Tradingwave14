"use client";
/* Market data client. Talks ONLY to the TradingWave API (never to upstream providers).
   Quotes live in a tiny external store keyed by instrument id, so a tick re-renders only the rows that show it. */
import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { API_URL } from "./api";

export type FeedStatus = "live" | "delayed" | "daily_reference" | "stale" | "market_closed" | "awaiting_feed" | "offline" | "illustrative" | "connecting";

export interface MarketInfo { state: string; next_change: number | null; tz: string; hours: string; holiday: string | null; holidays_verified: boolean; mode?: string }
export interface QuoteItem {
  id: string; name: string; short: string; group: string; kind: string; currency: string; decimals: number; exchange: string;
  price: number | null; change: number | null; change_pct: number | null; prev_close: number | null;
  open: number | null; high: number | null; low: number | null; volume: number | null;
  as_of: number | null; fetched_at: number | null; status: FeedStatus; source: string | null; source_url: string | null;
  change_basis: string | null; note: string | null; market: MarketInfo; age_seconds: number | null;
  /* every price names its provider, exchange, last update, status and instrument */
  provider: string | null; venue: string | null; exchange_name: string; instrument_id: string; last_update: number | null;
}
export interface BarRow { t: number; o: number; h: number; l: number; c: number; v: number }
export interface BarsResponse {
  id: string; tf: string; status: FeedStatus; source: string | null; source_url: string | null; as_of: number | null; provider: string | null; venue: string | null;
  bars: BarRow[]; note: string | null; indicators: Record<string, Record<string, (number | null)[]>>; name: string; short: string; decimals: number;
  market: MarketInfo & { name: string; local_time: string };
}
export interface MoverRow { id: string; symbol: string; name: string; price: number | null; change: number | null; change_pct: number | null; volume: number | null; market_cap: number | null; decimals: number; status: FeedStatus; as_of: number | null }
export interface MoversResponse { market: string; kind: string; status: FeedStatus; rows: MoverRow[]; universe: string; source: string | null; as_of: number | null; note: string | null; change_basis?: string | null; market_state: { state: string; name: string } }
export interface NewsItem { id: string; title: string; url: string; source: string; published_at: number; category: string; region: string; tags: string[]; summary: string | null; image: string | null; provider: string }
export interface NewsResponse { status: "ok" | "offline"; items: NewsItem[]; feeds: { id: string; publisher: string; ok: boolean; items?: number; terms: string }[]; licensed_feed: boolean; as_of: number; note: string | null }
export interface CalendarEvent { id: string; title: string; country: string; time: number; importance: "low" | "medium" | "high"; actual: string | null; forecast: string | null; previous: string | null; unit: string | null; provider: string }
export interface CalendarResponse { status: FeedStatus; events: CalendarEvent[]; source: string | null; as_of: number | null; note: string | null }
export interface SessionRow { id: string; name: string; tz: string; region: string; mode: string; local_time: string; hours: string; notes: string | null; holidays_verified: boolean; holidays_source: string | null; holiday: string | null; state: string; next_change: number | null }
export interface CatalogItem { id: string; name: string; short: string; group: string; kind: string; exchange: string; exchange_name: string; currency: string; decimals: number; feed: boolean; sources: string[]; providers: string[]; status: FeedStatus; venues: string[]; timeframes: string[] }
/** A live 1-minute candle built by the gateway from one exchange's trades. */
export interface LiveBar extends BarRow { id: string; tf: "1m"; provider: string; venue: string }

/* ------------------------------------------------------------------ connection state */
export type Conn = "connecting" | "online" | "waking" | "offline";
let conn: Conn = "connecting";
const connListeners = new Set<() => void>();
function setConn(c: Conn) { if (c !== conn) { conn = c; connListeners.forEach((l) => l()); } }
export function useConnection(): Conn {
  return useSyncExternalStore((l) => { connListeners.add(l); return () => { connListeners.delete(l); }; }, () => conn, () => "connecting");
}

export class MarketApiError extends Error {}

/** GET with timeout. The free API host sleeps; the first call may take ~30-60 s while it wakes. */
export async function mget<T>(path: string, timeoutMs = 45000): Promise<T> {
  const ctl = new AbortController();
  const wake = setTimeout(() => { if (conn !== "online") setConn("waking"); }, 4000);
  const t = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    const r = await fetch(`${API_URL}${path}`, { signal: ctl.signal, headers: { Accept: "application/json" } });
    if (!r.ok) {
      if (r.status >= 502) setConn("offline");
      throw new MarketApiError(`HTTP ${r.status}`);
    }
    setConn("online");
    return (await r.json()) as T;
  } catch (e) {
    if (!(e instanceof MarketApiError)) setConn("offline");
    throw e instanceof MarketApiError ? e : new MarketApiError("unreachable");
  } finally { clearTimeout(t); clearTimeout(wake); }
}

/* ------------------------------------------------------------------ quote store */
const quotes = new Map<string, QuoteItem>();
const idListeners = new Map<string, Set<() => void>>();
const refCount = new Map<string, number>();
let lastUpdate = 0;

function emit(id: string) { idListeners.get(id)?.forEach((l) => l()); }

/* live 1-minute candles (from the stream), one listener set per id */
const barListeners = new Map<string, Set<(b: LiveBar) => void>>();
function putBars(items: LiveBar[]) { for (const b of items) barListeners.get(b.id)?.forEach((l) => l(b)); }
/** Call ``fn`` for every live 1-minute candle of ``id`` (the component must also be subscribed to the id). */
export function useLiveBars(id: string | null, fn: (b: LiveBar) => void) {
  const ref = useRef(fn);
  useEffect(() => { ref.current = fn; }, [fn]);
  useEffect(() => {
    if (!id) return;
    const l = (b: LiveBar) => ref.current(b);
    let s = barListeners.get(id); if (!s) { s = new Set(); barListeners.set(id, s); }
    s.add(l);
    return () => { s!.delete(l); };
  }, [id]);
}
export function putQuotes(items: QuoteItem[]) {
  lastUpdate = Date.now();
  for (const it of items) { quotes.set(it.id, it); emit(it.id); }
}
export function useQuote(id: string): QuoteItem | undefined {
  return useSyncExternalStore(
    (l) => { let s = idListeners.get(id); if (!s) { s = new Set(); idListeners.set(id, s); } s.add(l); return () => { s!.delete(l); }; },
    () => quotes.get(id), () => undefined,
  );
}

/* ------------------------------------------------------------------ stream (one socket per tab, shared) */
let ws: WebSocket | null = null;
let wsState: "idle" | "open" | "closed" = "idle";
let retry = 0;
let pollTimer: ReturnType<typeof setInterval> | null = null;
let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

const wsUrl = () => API_URL.replace(/^http/, "ws") + "/market/stream";
const subscribedIds = () => [...refCount.entries()].filter(([, n]) => n > 0).map(([k]) => k);

async function pollOnce() {
  const ids = subscribedIds();
  if (!ids.length) return;
  for (let i = 0; i < ids.length; i += 80) {
    try { const r = await mget<{ items: QuoteItem[] }>(`/market/snapshot?ids=${encodeURIComponent(ids.slice(i, i + 80).join(","))}`); putQuotes(r.items); } catch { /* conn state already updated */ }
  }
}
function startPolling() { if (!pollTimer) { pollTimer = setInterval(pollOnce, 15000); } }
function stopPolling() { if (pollTimer) { clearInterval(pollTimer); pollTimer = null; } }

function connect() {
  if (typeof window === "undefined" || ws) return;
  try { ws = new WebSocket(wsUrl()); } catch { ws = null; startPolling(); return; }
  ws.onopen = () => {
    wsState = "open"; retry = 0; setConn("online"); stopPolling();
    const ids = subscribedIds();
    if (ids.length) ws?.send(JSON.stringify({ op: "subscribe", ids }));
  };
  ws.onmessage = (e) => {
    try {
      const m = JSON.parse(e.data as string);
      if ((m.type === "quotes" || m.type === "snapshot") && Array.isArray(m.items)) putQuotes(m.items);
      else if (m.type === "bars" && Array.isArray(m.items)) putBars(m.items);
    } catch { /* ignore */ }
  };
  ws.onclose = () => {
    ws = null; wsState = "closed"; startPolling();
    if (subscribedIds().length) {
      retry += 1;
      const delay = Math.min(60000, 1000 * 2 ** Math.min(retry, 6)) * (0.8 + Math.random() * 0.4);
      reconnectTimer = setTimeout(() => { reconnectTimer = null; connect(); }, delay);
    }
  };
  ws.onerror = () => { /* onclose follows */ };
}

function subscribe(ids: string[]) {
  const fresh: string[] = [];
  for (const id of ids) { const n = refCount.get(id) || 0; refCount.set(id, n + 1); if (n === 0) fresh.push(id); }
  if (!fresh.length) return;
  if (ws && wsState === "open") ws.send(JSON.stringify({ op: "subscribe", ids: fresh }));
  else {
    // first paint: one REST snapshot while the socket connects (the API may be waking up)
    mget<{ items: QuoteItem[] }>(`/market/snapshot?ids=${encodeURIComponent(fresh.join(","))}`).then((r) => putQuotes(r.items)).catch(() => {});
    connect();
  }
}
function unsubscribe(ids: string[]) {
  const gone: string[] = [];
  for (const id of ids) { const n = (refCount.get(id) || 1) - 1; refCount.set(id, n); if (n <= 0) { refCount.delete(id); gone.push(id); } }
  if (gone.length && ws && wsState === "open") ws.send(JSON.stringify({ op: "unsubscribe", ids: gone }));
  if (!subscribedIds().length) { stopPolling(); if (reconnectTimer) clearTimeout(reconnectTimer); }
}

/** Subscribe a component to a set of instrument ids for its lifetime. */
export function useMarketSubscription(ids: string[]) {
  const key = ids.join(",");
  useEffect(() => {
    const list = key ? key.split(",") : [];
    subscribe(list);
    return () => unsubscribe(list);
  }, [key]);
}

export function retryConnection() { setConn("connecting"); pollOnce(); if (!ws) connect(); }
export const lastQuoteUpdate = () => lastUpdate;

/* ------------------------------------------------------------------ generic fetch hook with refresh */
export function useMarketFetch<T>(path: string | null, refreshMs = 0) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(!!path);
  const [nonce, setNonce] = useState(0);
  const alive = useRef(true);
  useEffect(() => () => { alive.current = false; }, []);
  useEffect(() => {
    if (!path) return;
    let cancelled = false;
    const load = () => mget<T>(path).then((d) => { if (!cancelled) { setData(d); setError(null); } }).catch((e: Error) => { if (!cancelled) setError(e.message); }).finally(() => { if (!cancelled) setLoading(false); });
    setLoading(true);
    load();
    const t = refreshMs ? setInterval(() => { if (document.visibilityState === "visible") load(); }, refreshMs) : null;
    return () => { cancelled = true; if (t) clearInterval(t); };
  }, [path, refreshMs, nonce]);
  return useMemo(() => ({ data, error, loading, reload: () => setNonce((n) => n + 1) }), [data, error, loading]);
}

/* ------------------------------------------------------------------ formatting */
export function fmtPrice(v: number | null | undefined, decimals = 2) {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return new Intl.NumberFormat("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }).format(v);
}
export function fmtChange(v: number | null | undefined, decimals = 2) {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${fmtPrice(Math.abs(v), decimals)}`;
}
export function fmtPct(v: number | null | undefined) {
  if (v === null || v === undefined || Number.isNaN(v)) return "—";
  return `${v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v).toFixed(2)}%`;
}
export function fmtVolume(v: number | null | undefined) {
  if (v === null || v === undefined || Number.isNaN(v) || v === 0) return "—";
  return new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 2 }).format(v);
}
export function fmtTime(ts: number | null | undefined, tz?: string, withDate = false) {
  if (!ts) return "—";
  return new Date(ts * 1000).toLocaleString("en-IN", { timeZone: tz, hour: "2-digit", minute: "2-digit", ...(withDate ? { day: "2-digit", month: "short" } : {}), hour12: false });
}
export function ago(ts: number | null | undefined) {
  if (!ts) return "—";
  const s = Math.max(0, Date.now() / 1000 - ts);
  if (s < 60) return `${Math.round(s)}s ago`;
  if (s < 3600) return `${Math.round(s / 60)}m ago`;
  if (s < 86400) return `${Math.round(s / 3600)}h ago`;
  return `${Math.round(s / 86400)}d ago`;
}
/** One-line provenance for a price: provider · exchange · updated · status · id. */
export function provenance(q: Pick<QuoteItem, "source" | "exchange_name" | "last_update" | "status" | "instrument_id"> | undefined, tz?: string) {
  if (!q) return "";
  return [`Provider: ${q.source ?? "none"}`, `Exchange: ${q.exchange_name}`, `Updated: ${q.last_update ? fmtTime(q.last_update, tz, true) : "—"}`,
    `Status: ${STATUS_LABEL[q.status] ?? q.status}`, `ID: ${q.instrument_id}`].join(" · ");
}
export const STATUS_LABEL: Record<string, string> = {
  live: "LIVE", delayed: "DELAYED", daily_reference: "DAILY REFERENCE", stale: "STALE", market_closed: "MARKET CLOSED",
  awaiting_feed: "AWAITING FEED", offline: "OFFLINE", illustrative: "ILLUSTRATIVE", connecting: "CONNECTING",
};
export const STATE_LABEL: Record<string, string> = {
  open: "Open", closed: "Closed", pre_open: "Pre-open", pre_market: "Pre-market", break: "Lunch break", holiday: "Holiday", weekend: "Weekend",
};
