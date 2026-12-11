"use client";
import { useEffect, useRef } from "react";

/* Decorative, procedurally generated candlesticks drifting behind the hero. NOT market data:
   the parent labels it "Illustrative". Pauses off-screen / in background tabs; static under reduced motion. */
function prng(seed: number) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }

export function CandleField({ className }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const cv = ref.current; if (!cv) return;
    const ctx = cv.getContext("2d"); if (!ctx) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const css = (n: string) => getComputedStyle(document.documentElement).getPropertyValue(`--${n}`).trim().split(/\s+/).join(",");
    let up = css("up"), down = css("down"), acc = css("accent"), acc2 = css("accent-2");
    const r = prng(7);
    const STEP = 14;
    type C = { o: number; c: number; h: number; l: number };
    const series: C[] = [];
    let p = 0.5;
    const next = () => {
      const o = p; const drift = Math.sin(series.length / 23) * 0.004 + Math.sin(series.length / 7) * 0.002;
      const c = Math.min(0.9, Math.max(0.1, o + (r() - 0.5) * 0.035 + drift));
      series.push({ o, c, h: Math.max(o, c) + r() * 0.018, l: Math.min(o, c) - r() * 0.018 }); p = c;
    };
    let W = 0, H = 0, dpr = 1, offset = 0, raf = 0, visible = true, last = performance.now();
    const resize = () => {
      dpr = Math.min(2, window.devicePixelRatio || 1);
      W = cv.clientWidth; H = cv.clientHeight; cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      while (series.length < Math.ceil(W / STEP) + 4) next();
    };
    const draw = () => {
      ctx.clearRect(0, 0, W, H);
      const n = Math.ceil(W / STEP) + 2, start = series.length - n;
      const y = (v: number) => H * 0.12 + (1 - v) * H * 0.7;
      // moving-average glow line
      ctx.beginPath();
      for (let i = 0; i < n; i++) {
        const k = start + i; let s = 0, m = 0;
        for (let j = Math.max(0, k - 8); j <= k; j++) { s += series[j].c; m++; }
        const x = i * STEP - offset, yy = y(s / m);
        if (i === 0) ctx.moveTo(x, yy); else ctx.lineTo(x, yy);
      }
      const g = ctx.createLinearGradient(0, 0, W, 0); g.addColorStop(0, `rgba(${acc},0)`); g.addColorStop(0.5, `rgba(${acc},0.55)`); g.addColorStop(1, `rgba(${acc2},0.7)`);
      ctx.strokeStyle = g; ctx.lineWidth = 1.6; ctx.shadowColor = `rgba(${acc},0.6)`; ctx.shadowBlur = 12; ctx.stroke(); ctx.shadowBlur = 0;
      for (let i = 0; i < n; i++) {
        const cnd = series[start + i]; const x = i * STEP - offset + STEP / 2; const isUp = cnd.c >= cnd.o;
        const fade = Math.min(1, (i / n) * 1.6) * 0.55;
        ctx.strokeStyle = `rgba(${isUp ? up : down},${fade * 0.7})`; ctx.fillStyle = `rgba(${isUp ? up : down},${fade * (isUp ? 0.35 : 0.5)})`;
        ctx.beginPath(); ctx.moveTo(x, y(cnd.h)); ctx.lineTo(x, y(cnd.l)); ctx.lineWidth = 1; ctx.stroke();
        const top = y(Math.max(cnd.o, cnd.c)), hgt = Math.max(1.5, Math.abs(y(cnd.o) - y(cnd.c)));
        ctx.fillRect(x - 4, top, 8, hgt); ctx.strokeRect(x - 4 + 0.5, top + 0.5, 7, hgt - 1);
      }
    };
    const loop = (t: number) => {
      raf = requestAnimationFrame(loop);
      if (!visible || document.hidden) { last = t; return; }
      const dt = Math.min(64, t - last); last = t;
      offset += dt * 0.012;
      if (offset >= STEP) { offset -= STEP; next(); if (series.length > 4000) series.splice(0, 2000); }
      draw();
    };
    resize(); draw();
    const ro = new ResizeObserver(() => { resize(); draw(); }); ro.observe(cv);
    const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; }); io.observe(cv);
    const mo = new MutationObserver(() => { up = css("up"); down = css("down"); acc = css("accent"); acc2 = css("accent-2"); draw(); });
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    if (!reduce) raf = requestAnimationFrame(loop);
    return () => { cancelAnimationFrame(raf); ro.disconnect(); io.disconnect(); mo.disconnect(); };
  }, []);
  return <canvas ref={ref} className={className} aria-hidden />;
}
