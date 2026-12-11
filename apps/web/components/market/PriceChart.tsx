"use client";
/* Lightweight Charts (Apache-2.0, © TradingView, Inc.) renderer for "Markets in Motion".
   The TradingView attribution logo stays enabled as the licence's NOTICE requires. */
import { useEffect, useImperativeHandle, useRef, forwardRef } from "react";
import {
  AreaSeries, CandlestickSeries, ColorType, CrosshairMode, HistogramSeries, LineSeries, LineStyle, createChart,
  type IChartApi, type ISeriesApi, type SeriesType, type Time, type UTCTimestamp,
} from "lightweight-charts";
import { useChartColors } from "@/components/charts/colors";
import type { BarRow, BarsResponse } from "@/lib/market";

export type Overlay = "volume" | "ema" | "sma" | "vwap" | "bb" | "supertrend" | "rsi" | "macd";
export interface ChartHandle {
  zoom: (dir: 1 | -1) => void; reset: () => void;
  tick: (price: number, ts: number, tfSec: number) => void;
  /** merge a live 1-minute candle (same exchange as the loaded bars) into the current bar */
  bar: (b: { t: number; o: number; h: number; l: number; c: number; v: number }, tfSec: number) => void;
}
export interface Hover { t: number; o: number; h: number; l: number; c: number; v: number }

export const SPEC: Record<Exclude<Overlay, "volume">, string> = {
  ema: "ema:20", sma: "sma:50", vwap: "vwap", bb: "bb:20:2", supertrend: "supertrend:10:3", rsi: "rsi:14", macd: "macd:12:26:9",
};

function tzOffset(tz: string, at: number): number {
  try {
    const d = new Date(at * 1000);
    const parts = new Intl.DateTimeFormat("en-US", { timeZone: tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", second: "2-digit" }).formatToParts(d);
    const g = (t: string) => Number(parts.find((p) => p.type === t)?.value);
    return (Date.UTC(g("year"), g("month") - 1, g("day"), g("hour"), g("minute"), g("second")) - d.getTime()) / 1000;
  } catch { return 0; }
}

interface Props {
  data: BarsResponse; mode: "candles" | "line"; overlays: Set<Overlay>; tz: string; height: number;
  onHover?: (h: Hover | null) => void;
}

export const PriceChart = forwardRef<ChartHandle, Props>(function PriceChart({ data, mode, overlays, tz, height, onHover }, ref) {
  const box = useRef<HTMLDivElement>(null);
  const chart = useRef<IChartApi | null>(null);
  const series = useRef<ISeriesApi<SeriesType>[]>([]);
  const last = useRef<{ t: number; o: number; h: number; l: number; c: number; v: number; baseV: number; off: number; kind: "candle" | "line" } | null>(null);
  // volume of live minutes that started after the loaded data was fetched (earlier minutes are already in the REST bar)
  const minutes = useRef<{ cutoff: number; vol: Map<number, number> }>({ cutoff: 0, vol: new Map() });
  const volSeries = useRef<ISeriesApi<"Histogram"> | null>(null);
  const drawnKey = useRef<string>("");
  const c = useChartColors();

  const colors = useRef(c);
  useEffect(() => { colors.current = c; }, [c]);

  useImperativeHandle(ref, () => {
    const draw = () => {
      const b = last.current, main = series.current[0];
      if (!b || !main) return;
      const time = (b.t + b.off) as UTCTimestamp;
      try {
        if (b.kind === "line") (main as ISeriesApi<"Area">).update({ time, value: b.c });
        else (main as ISeriesApi<"Candlestick">).update({ time, open: b.o, high: b.h, low: b.l, close: b.c });
        volSeries.current?.update({ time, value: b.v, color: b.c >= b.o ? colors.current.accentSoft : colors.current.downSoft });
      } catch { /* out-of-order update */ }
    };
    return {
    zoom: (dir) => {
      const ts = chart.current?.timeScale(); if (!ts) return;
      const cur = ts.options().barSpacing;
      ts.applyOptions({ barSpacing: Math.max(2, Math.min(40, cur * (dir > 0 ? 1.35 : 1 / 1.35))) });
    },
    reset: () => { chart.current?.timeScale().fitContent(); },
    tick: (price, ts, tfSec) => {
      const lb = last.current, main = series.current[0];
      if (!lb || !main || tfSec >= 86400) return;   // daily/weekly bars refresh from the API instead
      const bucket = ts - (ts % tfSec);
      if (bucket < lb.t) return;
      if (bucket === lb.t) { lb.h = Math.max(lb.h, price); lb.l = Math.min(lb.l, price); lb.c = price; }
      else { last.current = { ...lb, t: bucket, o: price, h: price, l: price, c: price, v: 0, baseV: 0 }; }
      draw();
    },
    bar: (m, tfSec) => {
      const lb = last.current;
      if (!lb || !series.current[0] || tfSec >= 86400) return;
      const bucket = m.t - (m.t % tfSec);
      if (bucket < lb.t) return;
      if (bucket > lb.t) last.current = { ...lb, t: bucket, o: m.o, h: m.h, l: m.l, c: m.c, v: 0, baseV: 0 };
      const b = last.current!;
      b.h = Math.max(b.h, m.h); b.l = Math.min(b.l, m.l); b.c = m.c;
      if (m.t >= minutes.current.cutoff) {
        minutes.current.vol.set(m.t, m.v);
        let add = 0;
        minutes.current.vol.forEach((v, t) => { if (t >= b.t && t < b.t + tfSec) add += v; });
        b.v = b.baseV + add;
      }
      draw();
    },
  };
  }, []);

  // create once per theme
  useEffect(() => {
    if (!box.current) return;
    const ch = createChart(box.current, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: "transparent" }, textColor: c.muted, fontFamily: "var(--font-geist-mono), monospace", fontSize: 11, attributionLogo: true,
        panes: { separatorColor: c.line, separatorHoverColor: c.accentSoft, enableResize: true } },
      grid: { vertLines: { color: c.line.replace(/[\d.]+\)$/, "0.25)") }, horzLines: { color: c.line.replace(/[\d.]+\)$/, "0.25)") } },
      rightPriceScale: { borderColor: c.line },
      timeScale: { borderColor: c.line, timeVisible: true, secondsVisible: false, rightOffset: 6 },
      crosshair: { mode: CrosshairMode.Normal, vertLine: { color: c.accent, style: LineStyle.Dashed, labelBackgroundColor: c.bg }, horzLine: { color: c.accent, style: LineStyle.Dashed, labelBackgroundColor: c.bg } },
    });
    chart.current = ch;
    return () => { ch.remove(); chart.current = null; series.current = []; };
  }, [c]);

  // (re)draw series when data / options change
  useEffect(() => {
    const ch = chart.current;
    if (!ch) return;
    const key = `${data.id}:${data.tf}:${mode}`;
    const keep = drawnKey.current === key ? ch.timeScale().getVisibleLogicalRange() : null;
    drawnKey.current = key;
    series.current.forEach((s) => { try { ch.removeSeries(s); } catch { /* already gone */ } });
    series.current = [];
    // remove empty panes left from a previous draw
    while (ch.panes().length > 1) ch.removePane(ch.panes().length - 1);
    const bars = data.bars;
    if (!bars.length) return;
    const off = tzOffset(tz, bars[bars.length - 1].t);
    const T = (t: number) => (t + off) as UTCTimestamp;
    const ind = data.indicators;
    const line = (vals: (number | null)[] | undefined, color: string, pane = 0, width: 1 | 2 = 1, dashed = false) => {
      if (!vals) return;
      const s = ch.addSeries(LineSeries, { color, lineWidth: width, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false, lineStyle: dashed ? LineStyle.Dashed : LineStyle.Solid }, pane);
      s.setData(bars.map((b, i) => (vals[i] === null || vals[i] === undefined ? { time: T(b.t) } : { time: T(b.t), value: vals[i] as number })));
      series.current.push(s);
    };
    const flat = bars.every((b: BarRow) => b.o === b.c && b.h === b.l);
    const lb = bars[bars.length - 1];
    last.current = { t: lb.t, o: lb.o, h: lb.h, l: lb.l, c: lb.c, v: lb.v, baseV: lb.v, off, kind: mode === "line" || flat ? "line" : "candle" };
    const asOf = data.as_of ?? lb.t;
    minutes.current = { cutoff: asOf - (asOf % 60) + 60, vol: new Map() };
    volSeries.current = null;
    if (mode === "line" || flat) {
      const s = ch.addSeries(AreaSeries, { lineColor: c.accent, topColor: c.accentSoft, bottomColor: "rgba(0,0,0,0)", lineWidth: 2, priceLineColor: c.accent });
      s.setData(bars.map((b) => ({ time: T(b.t), value: b.c })));
      series.current.push(s);
    } else {
      const s = ch.addSeries(CandlestickSeries, { upColor: c.up, downColor: c.down, borderUpColor: c.up, borderDownColor: c.down, wickUpColor: c.up, wickDownColor: c.down });
      s.setData(bars.map((b) => ({ time: T(b.t), open: b.o, high: b.h, low: b.l, close: b.c })));
      series.current.push(s);
    }
    if (overlays.has("volume") && bars.some((b) => b.v > 0)) {
      const v = ch.addSeries(HistogramSeries, { priceFormat: { type: "volume" }, priceScaleId: "vol", lastValueVisible: false, priceLineVisible: false });
      ch.priceScale("vol").applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });
      v.setData(bars.map((b) => ({ time: T(b.t), value: b.v, color: b.c >= b.o ? c.accentSoft : c.downSoft })));
      series.current.push(v);
      volSeries.current = v;
    }
    if (overlays.has("ema")) line(ind[SPEC.ema]?.value, "#f5b84b", 0, 2);
    if (overlays.has("sma")) line(ind[SPEC.sma]?.value, c.accent2, 0, 2);
    if (overlays.has("vwap")) line(ind[SPEC.vwap]?.value, "#c084fc", 0, 2, true);
    if (overlays.has("bb")) { const b = ind[SPEC.bb]; line(b?.upper, "rgba(148,163,184,.8)"); line(b?.middle, "rgba(148,163,184,.5)", 0, 1, true); line(b?.lower, "rgba(148,163,184,.8)"); }
    if (overlays.has("supertrend") && ind[SPEC.supertrend]) {
      const st = ind[SPEC.supertrend];
      const s = ch.addSeries(LineSeries, { lineWidth: 2, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false });
      s.setData(bars.map((b, i) => (st.value[i] === null ? { time: T(b.t) } : { time: T(b.t), value: st.value[i] as number, color: (st.direction?.[i] ?? 1) > 0 ? c.up : c.down })));
      series.current.push(s);
    }
    let pane = 1;
    if (overlays.has("rsi") && ind[SPEC.rsi]) {
      line(ind[SPEC.rsi].value, c.accent, pane, 2);
      const g = ch.addSeries(LineSeries, { color: "rgba(148,163,184,.35)", lineWidth: 1, lineStyle: LineStyle.Dotted, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false }, pane);
      g.setData([...bars.map((b) => ({ time: T(b.t), value: 70 }))]); series.current.push(g);
      const g2 = ch.addSeries(LineSeries, { color: "rgba(148,163,184,.35)", lineWidth: 1, lineStyle: LineStyle.Dotted, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false }, pane);
      g2.setData([...bars.map((b) => ({ time: T(b.t), value: 30 }))]); series.current.push(g2);
      pane++;
    }
    if (overlays.has("macd") && ind[SPEC.macd]) {
      const m = ind[SPEC.macd];
      const h = ch.addSeries(HistogramSeries, { priceLineVisible: false, lastValueVisible: false }, pane);
      h.setData(bars.map((b, i) => (m.hist?.[i] === null || m.hist?.[i] === undefined ? { time: T(b.t) } : { time: T(b.t), value: m.hist[i] as number, color: (m.hist[i] as number) >= 0 ? c.accentSoft : c.downSoft })));
      series.current.push(h);
      line(m.macd, c.accent2, pane, 2); line(m.signal, "#f5b84b", pane, 1);
      pane++;
    }
    const panes = ch.panes();
    for (let i = 1; i < panes.length; i++) panes[i].setHeight(Math.round(height * 0.18));
    if (keep) ch.timeScale().setVisibleLogicalRange(keep); else ch.timeScale().fitContent();
    const main = series.current[0];
    const handler = (p: { time?: Time; seriesData: Map<ISeriesApi<SeriesType>, unknown> }) => {
      if (!onHover) return;
      if (!p.time) { onHover(null); return; }
      const t = (p.time as number) - off;
      const b = bars.find((x) => x.t === t);
      onHover(b ? { ...b } : null);
      void main;
    };
    ch.subscribeCrosshairMove(handler);
    return () => { try { ch.unsubscribeCrosshairMove(handler); } catch { /* chart removed */ } };
  }, [data, mode, overlays, tz, c, height, onHover]);

  return <div ref={box} style={{ height }} className="w-full" role="img" aria-label={`${data.short} price chart, ${data.tf} bars`} />;
});
