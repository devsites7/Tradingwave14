"use client";
import Link from "next/link";
import { memo } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, ArrowUpRight, Radio } from "lucide-react";
import { cn } from "@/lib/format";
import { fmtPct, fmtPrice, useMarketSubscription, useQuote } from "@/lib/market";
import { FlashNumber, StatusBadge } from "@/components/market/Status";
import { useSessions, SessionChip } from "@/components/market/Sessions";
import { CandleField } from "./CandleField";
import { RotatingWords, SplitReveal } from "./Kinetic";

const PULSE = ["BTCUSD", "ETHUSD", "NIFTY50", "SPX", "EURUSD", "USDINR"];
const EASE = [0.22, 1, 0.36, 1] as const;

const PulseRow = memo(function PulseRow({ id }: { id: string }) {
  const q = useQuote(id);
  const has = q && q.price !== null;
  const up = (q?.change ?? 0) >= 0;
  return (
    <li className="flex items-center justify-between gap-3 py-2.5">
      <div className="min-w-0">
        <div className="text-[13px] font-medium">{q?.short ?? id}</div>
        <div className="mt-0.5 flex items-center gap-1.5 text-[10px] text-subtle">{q && <StatusBadge status={q.status} className="!px-1.5 !py-0 !text-[9px]" />}<span className="truncate">{q?.source ?? (q ? "no licensed source yet" : "")}</span></div>
      </div>
      <div className="text-right">
        {has ? (<>
          <FlashNumber value={q.price} text={fmtPrice(q.price, q.decimals)} className="block text-[15px] font-medium" />
          <span className={cn("num text-[11px]", up ? "text-up" : "text-down")}>{fmtPct(q.change_pct)}</span>
        </>) : <span className="text-[11px] text-subtle">{q ? (q.status === "offline" ? "offline" : "awaiting feed") : <span className="inline-block h-4 w-16 animate-pulse rounded bg-raised" />}</span>}
      </div>
    </li>
  );
});

function MarketPulse() {
  useMarketSubscription(PULSE);
  const { data } = useSessions();
  const ex = (data?.exchanges ?? []).filter((s) => ["NSE", "NYSE", "LSE", "TSE", "HKEX", "CRYPTO"].includes(s.id));
  return (
    <div className="relative">
      <div className="absolute -inset-10 -z-10 rounded-[48px] bg-[radial-gradient(55%_55%_at_60%_40%,rgb(var(--accent)/0.22),transparent_70%)] blur-2xl" aria-hidden />
      <div className="card-premium overflow-hidden backdrop-blur-xl">
        <div className="glow-ring" aria-hidden />
        <div className="flex items-center justify-between border-b border-line/60 px-4 py-3">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.16em] text-muted"><Radio size={13} className="text-accent" /> Market pulse</div>
          <Link href="/markets" className="inline-flex items-center gap-1 text-[11px] text-accent hover:underline">All markets <ArrowUpRight size={12} /></Link>
        </div>
        <ul className="divide-y divide-line/50 px-4">{PULSE.map((id) => <PulseRow key={id} id={id} />)}</ul>
        <div className="border-t border-line/60 px-4 py-3">
          <div className="label mb-2">Sessions now</div>
          <div className="flex flex-wrap gap-1.5">{ex.length ? ex.map((s) => <SessionChip key={s.id} s={s} />) : Array.from({ length: 6 }).map((_, i) => <span key={i} className="h-5 w-20 animate-pulse rounded-full bg-raised" />)}</div>
        </div>
      </div>
    </div>
  );
}

export function Hero() {
  const reduce = useReducedMotion();
  return (
    <section className="noise relative isolate overflow-hidden">
      <div className="absolute inset-0 -z-20 bg-[radial-gradient(80%_60%_at_50%_-10%,rgb(var(--accent-2)/0.16),transparent_60%),radial-gradient(50%_40%_at_90%_30%,rgb(var(--accent)/0.12),transparent_70%)]" aria-hidden />
      <div className="grid-bg absolute inset-0 -z-10 [mask-image:radial-gradient(75%_65%_at_50%_35%,black,transparent)]" aria-hidden />
      <CandleField className="absolute inset-x-0 bottom-0 -z-10 h-[78%] w-full opacity-70 [mask-image:linear-gradient(to_top,transparent,black_30%,black_70%,transparent)]" />
      <div className="mx-auto grid max-w-[1440px] items-center gap-14 px-5 pb-20 pt-14 md:px-8 lg:grid-cols-[1.25fr_0.9fr] lg:pb-28 lg:pt-24">
        <div>
          <motion.div initial={reduce ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, ease: EASE }}
            className="inline-flex items-center gap-2.5 rounded-full border border-line/80 bg-surface/60 py-1 pl-1 pr-3 text-xs text-muted backdrop-blur">
            <span className="rounded-full bg-accent/15 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-accent">TradingWave</span>
            Market intelligence for <RotatingWords words={["Indian equities", "derivatives", "commodities", "global indices", "crypto", "forex"]} className="font-medium text-fg" />
          </motion.div>
          <SplitReveal lines={["Navigate Markets.", "Trade With Intelligence."]} accentLast delay={0.15}
            className="mt-7 text-display font-semibold" />
          <motion.p initial={reduce ? false : { opacity: 0, y: 14, filter: "blur(6px)" }} animate={{ opacity: 1, y: 0, filter: "blur(0px)" }} transition={{ duration: 0.9, ease: EASE, delay: 0.75 }}
            className="mt-7 max-w-2xl text-base leading-relaxed text-muted md:text-lg">
            Discover global financial markets, track opportunities, analyze market movements and automate your trading strategies with TradingWave — your intelligent destination for modern trading.
          </motion.p>
          <motion.div initial={reduce ? false : { opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7, ease: EASE, delay: 0.9 }} className="mt-9 flex flex-wrap gap-3">
            <Link href="/markets" className="btn-primary group h-12 px-6 text-[15px]">Explore Markets <ArrowRight size={16} className="transition group-hover:translate-x-0.5" /></Link>
            <Link href="/signup" className="btn-ghost h-12 px-6 text-[15px]">Create Free Account</Link>
          </motion.div>
          <motion.p initial={reduce ? false : { opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.8, delay: 1.1 }} className="mt-6 flex items-center gap-2 text-[11px] text-subtle">
            <StatusBadge status="illustrative" /> The moving candlesticks behind this text are a decorative animation, not market data.
          </motion.p>
        </div>
        <motion.div initial={reduce ? false : { opacity: 0, y: 24, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ duration: 1, ease: EASE, delay: 0.4 }}>
          <MarketPulse />
        </motion.div>
      </div>
    </section>
  );
}
