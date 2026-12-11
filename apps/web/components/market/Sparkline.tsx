"use client";
import { memo, useMemo, useState } from "react";
import { cn } from "@/lib/format";
import { fmtPrice, useMarketFetch, type BarsResponse } from "@/lib/market";

/** Interactive sparkline from real bars only. Renders nothing (a dashed baseline) without data. */
export const Sparkline = memo(function Sparkline({ id, enabled, daily, decimals = 2, className }: { id: string; enabled: boolean; daily?: boolean; decimals?: number; className?: string }) {
  const { data } = useMarketFetch<BarsResponse>(enabled ? `/market/bars?id=${id}&tf=${daily ? "1d" : "1h"}&limit=${daily ? 30 : 48}` : null, daily ? 1800000 : 300000);
  const [hi, setHi] = useState<number | null>(null);
  const W = 120, H = 36;
  const pts = useMemo(() => {
    const b = data?.bars ?? [];
    if (b.length < 2) return null;
    const cs = b.map((x) => x.c), mn = Math.min(...cs), mx = Math.max(...cs), r = mx - mn || 1;
    return { cs, ts: b.map((x) => x.t), xy: cs.map((c, i) => [(i / (cs.length - 1)) * W, H - 3 - ((c - mn) / r) * (H - 6)] as [number, number]) };
  }, [data]);
  if (!pts) return <svg viewBox={`0 0 ${W} ${H}`} className={cn("h-9 w-28", className)} aria-hidden><line x1="0" x2={W} y1={H / 2} y2={H / 2} stroke="rgb(var(--line))" strokeDasharray="3 4" /></svg>;
  const up = pts.cs[pts.cs.length - 1] >= pts.cs[0];
  const d = pts.xy.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const col = up ? "rgb(var(--up))" : "rgb(var(--down))";
  const gid = `sg-${id}`;
  return (
    <div className="relative">
      <svg viewBox={`0 0 ${W} ${H}`} className={cn("h-9 w-28 cursor-crosshair", className)} role="img" aria-label={`${daily ? "30-day" : "48-hour"} trend ${up ? "up" : "down"}`}
        onPointerMove={(e) => { const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect(); setHi(Math.round(((e.clientX - r.left) / r.width) * (pts.cs.length - 1))); }}
        onPointerLeave={() => setHi(null)}>
        <defs><linearGradient id={gid} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor={col} stopOpacity=".28" /><stop offset="1" stopColor={col} stopOpacity="0" /></linearGradient></defs>
        <path d={`${d} L${W},${H} L0,${H} Z`} fill={`url(#${gid})`} />
        <path d={d} fill="none" stroke={col} strokeWidth="1.5" strokeLinejoin="round" />
        {hi !== null && pts.xy[hi] && <circle cx={pts.xy[hi][0]} cy={pts.xy[hi][1]} r="2.5" fill={col} />}
      </svg>
      {hi !== null && pts.cs[hi] !== undefined && (
        <div className="num pointer-events-none absolute -top-7 right-0 whitespace-nowrap rounded-md border border-line bg-surface px-1.5 py-0.5 text-[10px] text-fg shadow">
          {fmtPrice(pts.cs[hi], decimals)} · {new Date(pts.ts[hi] * 1000).toLocaleString("en-IN", { day: "2-digit", month: "short", ...(daily ? {} : { hour: "2-digit", minute: "2-digit" }) })}
        </div>
      )}
    </div>
  );
});
