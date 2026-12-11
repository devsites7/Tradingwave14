"use client";
import { memo, useEffect, useState } from "react";
import { cn } from "@/lib/format";
import { STATE_LABEL, useMarketFetch, type SessionRow } from "@/lib/market";

export function useSessions() {
  return useMarketFetch<{ server_time: number; exchanges: SessionRow[] }>("/market/sessions", 60000);
}

function useNow(ms = 30000) {
  const [n, setN] = useState(() => Date.now());
  useEffect(() => { const t = setInterval(() => setN(Date.now()), ms); return () => clearInterval(t); }, [ms]);
  return n;
}

const DOT: Record<string, string> = { open: "bg-up animate-pulse-dot", pre_open: "bg-warn", pre_market: "bg-subtle", break: "bg-warn", closed: "bg-subtle", holiday: "bg-down", weekend: "bg-subtle" };

export const SessionChip = memo(function SessionChip({ s, showTime = true }: { s: SessionRow; showTime?: boolean }) {
  const now = useNow();
  const local = new Date(now).toLocaleTimeString("en-IN", { timeZone: s.tz, hour: "2-digit", minute: "2-digit", hour12: false });
  const next = s.next_change ? new Date(s.next_change * 1000).toLocaleString("en-IN", { timeZone: s.tz, weekday: "short", hour: "2-digit", minute: "2-digit", hour12: false }) : null;
  const tip = [`${s.name}`, `Hours (${s.tz}): ${s.hours}`, s.holiday ? `Holiday: ${s.holiday}` : null, next ? `${s.state === "open" ? "Closes" : "Opens"} ${next} local` : null,
    s.holidays_verified ? null : "Holiday calendar not loaded for this date: status uses regular hours only", s.notes].filter(Boolean).join("\n");
  return (
    <span title={tip} className="inline-flex items-center gap-1.5 rounded-full border border-line/70 bg-bg/40 px-2 py-0.5 text-[10px] text-muted">
      <span className={cn("h-1.5 w-1.5 rounded-full", DOT[s.state] ?? "bg-subtle")} aria-hidden />
      <span className="font-semibold text-fg">{s.id}</span>
      <span>{STATE_LABEL[s.state] ?? s.state}</span>
      {showTime && s.mode === "regular" && <span className="num text-subtle">{local}</span>}
      {!s.holidays_verified && s.mode === "regular" && <span className="text-warn" aria-label="holiday calendar not verified">*</span>}
    </span>
  );
});

export function SessionsBoard({ regions }: { regions?: string[] }) {
  const { data } = useSessions();
  const now = useNow();
  const rows = (data?.exchanges ?? []).filter((s) => !regions || regions.includes(s.region));
  if (!data) return <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">{Array.from({ length: 6 }).map((_, i) => <div key={i} className="h-16 animate-pulse rounded-xl bg-raised/60" />)}</div>;
  return (
    <div>
      <ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {rows.map((s) => {
          const next = s.next_change ? new Date(s.next_change * 1000).toLocaleString("en-IN", { timeZone: "Asia/Kolkata", weekday: "short", hour: "2-digit", minute: "2-digit", hour12: false }) : null;
          return (
            <li key={s.id} className="flex items-center justify-between gap-3 rounded-xl border border-line/60 bg-surface/60 px-3.5 py-2.5">
              <div className="min-w-0">
                <div className="flex items-center gap-2"><span className={cn("h-2 w-2 rounded-full", DOT[s.state] ?? "bg-subtle")} /><span className="truncate text-sm font-medium">{s.name}</span></div>
                <div className="mt-0.5 truncate text-[11px] text-subtle">{s.hours} {s.mode === "regular" ? `· ${s.tz.split("/")[1]?.replace("_", " ") ?? s.tz}` : ""}{s.holiday ? ` · ${s.holiday}` : ""}</div>
              </div>
              <div className="shrink-0 text-right">
                <div className={cn("text-xs font-semibold", s.state === "open" ? "text-up" : s.state === "holiday" ? "text-down" : "text-muted")}>{STATE_LABEL[s.state] ?? s.state}{!s.holidays_verified && s.mode === "regular" ? "*" : ""}</div>
                <div className="num text-[10px] text-subtle">{s.mode === "regular" ? new Date(now).toLocaleTimeString("en-IN", { timeZone: s.tz, hour: "2-digit", minute: "2-digit", hour12: false }) : "—"}{next ? ` · ${s.state === "open" ? "closes" : "opens"} ${next} IST` : ""}</div>
              </div>
            </li>
          );
        })}
      </ul>
      <p className="mt-3 text-[11px] text-subtle">* Holiday calendar not loaded for this exchange/date; status follows regular hours. Official lists loaded: NSE/BSE/NFO 2026, NYSE/Nasdaq 2026–27. NSE has not yet published its 2027 list.</p>
    </div>
  );
}
