"use client";
import { useEffect, useMemo, useState } from "react";
import { cn } from "@/lib/format";
import { useMarketFetch, type CalendarResponse } from "@/lib/market";
import { AwaitingFeed, ConnectionNotice, Skeleton, SourceLine } from "./Status";

const COUNTRIES = [["", "All countries"], ["IN", "India"], ["US", "United States"], ["EU", "Euro area"], ["GB", "United Kingdom"], ["JP", "Japan"], ["CN", "China"], ["DE", "Germany"], ["AU", "Australia"]] as const;
const IMPORTANCE = [["", "All"], ["high", "High"], ["medium", "Medium"], ["low", "Low"]] as const;
const ZONES = [["Asia/Kolkata", "IST (India)"], ["UTC", "UTC"], ["America/New_York", "New York"], ["Europe/London", "London"], ["Asia/Tokyo", "Tokyo"], ["Asia/Singapore", "Singapore"]] as const;

function Dots({ level }: { level: string }) {
  const n = level === "high" ? 3 : level === "medium" ? 2 : 1;
  return <span className="inline-flex gap-0.5" aria-label={`${level} importance`}>{[0, 1, 2].map((i) => <span key={i} className={cn("h-1.5 w-3 rounded-full", i < n ? (n === 3 ? "bg-down" : n === 2 ? "bg-warn" : "bg-accent2") : "bg-line")} />)}</span>;
}

export function EconomicCalendar({ compact = false }: { compact?: boolean }) {
  const [country, setCountry] = useState("");
  const [imp, setImp] = useState("");
  const [tz, setTz] = useState("Asia/Kolkata");
  const [localTz, setLocalTz] = useState<string | null>(null);
  useEffect(() => {
    try { const z = Intl.DateTimeFormat().resolvedOptions().timeZone; if (z && z !== "Asia/Kolkata" && z !== "Asia/Calcutta") setLocalTz(z); } catch { /* ignore */ }
  }, []);
  const { data, error, loading } = useMarketFetch<CalendarResponse>(`/calendar?countries=${country}&importance=${imp}`, 900000);
  const events = useMemo(() => (data?.events ?? []).slice(0, compact ? 12 : 200), [data, compact]);
  const fmtDay = (t: number) => new Date(t * 1000).toLocaleDateString("en-IN", { timeZone: tz, weekday: "short", day: "2-digit", month: "short" });
  const fmtT = (t: number) => new Date(t * 1000).toLocaleTimeString("en-IN", { timeZone: tz, hour: "2-digit", minute: "2-digit", hour12: false });
  const sel = "h-9 rounded-lg border border-line bg-bg/60 px-2.5 text-xs text-fg focus:border-accent focus:outline-none";
  return (
    <div className="card-premium overflow-hidden">
      <div className="flex flex-wrap items-center gap-2 border-b border-line/60 p-3">
        <label className="sr-only" htmlFor="cal-country">Country</label>
        <select id="cal-country" className={sel} value={country} onChange={(e) => setCountry(e.target.value)}>{COUNTRIES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        <div role="radiogroup" aria-label="Importance" className="flex rounded-lg border border-line bg-bg/40 p-0.5">
          {IMPORTANCE.map(([v, l]) => <button key={v} role="radio" aria-checked={imp === v} onClick={() => setImp(v)} className={cn("h-8 rounded-md px-2.5 text-xs", imp === v ? "tab-active" : "text-muted hover:text-fg")}>{l}</button>)}
        </div>
        <label className="ml-auto flex items-center gap-2 text-xs text-subtle" htmlFor="cal-tz">Times in
          <select id="cal-tz" className={sel} value={tz} onChange={(e) => setTz(e.target.value)}>
            {ZONES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            {localTz && !ZONES.some(([v]) => v === localTz) && <option value={localTz}>Your time ({localTz})</option>}
          </select>
        </label>
      </div>
      <div className="overflow-x-auto p-2">
        {!data && loading ? <div className="space-y-2 p-2">{Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-9 w-full" />)}</div>
          : !data && error ? <div className="p-3"><ConnectionNotice /></div>
          : data && data.status === "awaiting_feed" ? (
            <div className="p-3">
              <AwaitingFeed title="Awaiting licensed economic-calendar feed">{data.note} RBI policy, Fed decisions, CPI/WPI, GDP, PMI and employment releases will list here with previous, forecast and actual values.</AwaitingFeed>
              <table className="table-tw mt-4 opacity-40" aria-hidden><thead><tr><th>Date</th><th>Time</th><th>Country</th><th>Event</th><th>Importance</th><th className="text-right">Actual</th><th className="text-right">Forecast</th><th className="text-right">Previous</th></tr></thead>
                <tbody>{Array.from({ length: 4 }).map((_, i) => <tr key={i}>{Array.from({ length: 8 }).map((__, j) => <td key={j}><Skeleton className="h-3 w-full" /></td>)}</tr>)}</tbody></table>
            </div>
          ) : (
            <table className="table-tw">
              <thead><tr><th>Date</th><th>Time</th><th>Country</th><th>Event</th><th>Importance</th><th className="text-right">Actual</th><th className="text-right">Forecast</th><th className="text-right">Previous</th></tr></thead>
              <tbody>
                {events.length ? events.map((e) => (
                  <tr key={e.id} className="hover:bg-raised/50">
                    <td className="text-muted">{fmtDay(e.time)}</td><td className="num">{fmtT(e.time)}</td><td className="num text-xs font-semibold">{e.country}</td>
                    <td className="max-w-[22rem] whitespace-normal">{e.title}</td><td><Dots level={e.importance} /></td>
                    <td className="num text-right font-medium text-fg">{e.actual ?? "—"}{e.actual && e.unit ? ` ${e.unit}` : ""}</td>
                    <td className="num text-right text-muted">{e.forecast ?? "—"}</td><td className="num text-right text-muted">{e.previous ?? "—"}</td>
                  </tr>
                )) : <tr><td colSpan={8} className="py-10 text-center text-sm text-muted">No events match these filters.</td></tr>}
              </tbody>
            </table>
          )}
      </div>
      <div className="border-t border-line/60 px-4 py-2.5"><SourceLine status={data?.status ?? "connecting"} source={data?.source ?? null} asOf={data?.as_of ?? null} /></div>
    </div>
  );
}
