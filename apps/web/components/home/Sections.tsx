"use client";
import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { ArrowRight, ArrowUpRight, BookOpen, Cpu, Database, Eye, GitBranch, Globe2, Lock, Microscope, ShieldCheck, Workflow } from "lucide-react";
import { PLATFORM_LINKS } from "@/components/site/nav";
import { ARTICLES } from "@/lib/learn";
import { fmtPct, STATE_LABEL, useMarketFetch, type MoversResponse, type NewsResponse } from "@/lib/market";
import { useSessions } from "@/components/market/Sessions";
import { StatusBadge } from "@/components/market/Status";
import { reveal, SectionHead } from "./Kinetic";

const EASE = [0.22, 1, 0.36, 1] as const;

export function Section({ id, children, className = "" }: { id?: string; children: React.ReactNode; className?: string }) {
  return <section id={id} className={`relative scroll-mt-20 border-t border-line/50 py-20 md:py-28 ${className}`}><div className="mx-auto max-w-[1440px] px-5 md:px-8">{children}</div></section>;
}

/* ---------------------------------------------------------------- Insights */
function FactCards() {
  const movers = useMarketFetch<MoversResponse>("/market/movers?market=crypto&kind=gainers&limit=1", 60000);
  const losers = useMarketFetch<MoversResponse>("/market/movers?market=crypto&kind=losers&limit=1", 60000);
  const news = useMarketFetch<NewsResponse>("/news?tags=central-banks&limit=1", 600000);
  const sess = useSessions();
  const open = (sess.data?.exchanges ?? []).filter((s) => s.mode === "regular" && s.state === "open");
  const total = (sess.data?.exchanges ?? []).filter((s) => s.mode === "regular").length;
  const g = movers.data?.rows[0], l = losers.data?.rows[0], n = news.data?.items[0];
  const facts = [
    { k: "Exchanges open now", v: sess.data ? `${open.length} of ${total}` : null, d: sess.data ? (open.map((s) => s.id).join(", ") || "None of the tracked exchanges is in its regular session") : null, s: "Exchange published hours" },
    { k: "Top 24h crypto gainer", v: g ? `${g.symbol} ${fmtPct(g.change_pct)}` : null, d: movers.data ? (g ? `Among ${movers.data.universe}` : movers.data.note) : null, s: movers.data?.source ?? "Coinbase Exchange" },
    { k: "Top 24h crypto decliner", v: l ? `${l.symbol} ${fmtPct(l.change_pct)}` : null, d: losers.data ? (l ? "Change over a rolling 24 hours" : losers.data.note) : null, s: losers.data?.source ?? "Coinbase Exchange" },
    { k: "Latest central-bank release", v: n ? n.source : null, d: n ? n.title : null, s: n ? new Date(n.published_at * 1000).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", hour12: false, timeZone: "Asia/Kolkata" }) + " IST" : "Official RSS", href: n?.url },
  ];
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {facts.map((f) => (
        <div key={f.k} className="rounded-xl border border-line/60 bg-bg/40 p-4">
          <div className="label">{f.k}</div>
          <div className="mt-2 min-h-[1.75rem] text-lg font-semibold tracking-tight">{f.v ?? <span className="inline-block h-5 w-32 animate-pulse rounded bg-raised" />}</div>
          <p className="mt-1 line-clamp-2 min-h-[2rem] text-xs text-muted">{f.href ? <a href={f.href} target="_blank" rel="noopener noreferrer" className="hover:text-fg hover:underline">{f.d}</a> : f.d}</p>
          <div className="mt-2 text-[10px] text-subtle">Source: {f.s}</div>
        </div>
      ))}
    </div>
  );
}

export function Insights() {
  const reduce = useReducedMotion();
  const picks = ["backtesting-pitfalls", "options-basics", "position-sizing", "reading-rsi"].map((s) => ARTICLES.find((a) => a.slug === s)!);
  return (
    <Section id="insights">
      <SectionHead eyebrow="Market insights & analysis" title="Facts, education and research — never blurred together."
        sub="Every card says what it is. Data-driven facts come straight from the feeds above; education explains how markets and tools work; research and recommendations are reserved for SEBI-registered analysts."
        action={<Link href="/learn" className="btn-ghost h-10 shrink-0">Learning Academy <ArrowRight size={14} /></Link>} />
      <div className="mt-12 grid gap-5 lg:grid-cols-[1.1fr_1fr]">
        <motion.div {...(reduce ? {} : reveal)} className="card-premium p-5 md:p-6">
          <div className="flex items-center justify-between"><span className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-accent"><Database size={14} /> Factual · from live data</span><StatusBadge status="live" /></div>
          <h3 className="mt-3 text-xl font-semibold tracking-tight">Today in the data</h3>
          <p className="mt-1 text-sm text-muted">Computed from the same sources as the dashboard. No commentary, no prediction.</p>
          <div className="mt-5"><FactCards /></div>
        </motion.div>
        <div className="grid gap-5">
          <motion.div {...(reduce ? {} : reveal)} className="card-premium p-5 md:p-6">
            <span className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-accent2"><BookOpen size={14} /> Education</span>
            <ul className="mt-4 divide-y divide-line/50">
              {picks.map((a) => (
                <li key={a.slug}>
                  <Link href={`/learn/${a.slug}`} className="group flex items-start justify-between gap-4 py-3">
                    <span><span className="block text-[11px] uppercase tracking-wider text-subtle">{a.category} · {a.minutes} min</span><span className="mt-1 block font-medium leading-snug group-hover:text-accent">{a.title}</span></span>
                    <ArrowUpRight size={16} className="mt-1 shrink-0 text-subtle transition group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-accent" />
                  </Link>
                </li>
              ))}
            </ul>
            <p className="mt-2 text-[11px] text-subtle">Topics: technical and fundamental concepts, commodity and forex basics, options & derivatives, algorithmic trading, risk management.</p>
          </motion.div>
          <motion.div {...(reduce ? {} : reveal)} className="relative overflow-hidden rounded-2xl border border-dashed border-line p-5 md:p-6">
            <span className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-[0.14em] text-subtle"><Lock size={14} /> Research & recommendations</span>
            <p className="mt-3 text-sm leading-relaxed text-muted">TradingWave does not publish buy/sell calls, price targets or daily outlooks. Research of that kind will appear here only from SEBI-registered Research Analysts, clearly labelled with their registration details.</p>
          </motion.div>
        </div>
      </div>
    </Section>
  );
}

/* ---------------------------------------------------------------- Platform intro */
export function PlatformIntro() {
  const reduce = useReducedMotion();
  return (
    <Section id="platform">
      <SectionHead eyebrow="Introducing TradingWave" title="From Market Intelligence to Intelligent Automation."
        sub="TradingWave brings market analysis, algorithmic strategy creation, backtesting and automated trading technology together in one powerful ecosystem."
        action={<Link href="/platform" className="btn-ghost h-10 shrink-0">Explore the platform <ArrowRight size={14} /></Link>} />
      <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {PLATFORM_LINKS.map((f, i) => (
          <motion.div key={f.href} initial={reduce ? false : { opacity: 0, y: 24 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "-60px" }} transition={{ duration: 0.7, ease: EASE, delay: (i % 3) * 0.08 }}>
            <Link href={f.href} className="card-premium hoverable group flex h-full flex-col p-6">
              <div className="flex items-center justify-between">
                <span className="grid h-11 w-11 place-items-center rounded-xl border border-line bg-gradient-to-br from-raised to-surface text-accent transition group-hover:border-accent/50 group-hover:shadow-glow"><f.icon size={19} /></span>
                <span className="num text-xs text-subtle">{String(i + 1).padStart(2, "0")}</span>
              </div>
              <h3 className="mt-8 text-lg font-semibold tracking-tight">{f.label}</h3>
              <p className="mt-1.5 text-sm text-muted">{f.desc}</p>
              <span className="mt-6 inline-flex items-center gap-1.5 text-sm font-medium text-accent">Learn more <ArrowRight size={14} className="transition group-hover:translate-x-1" /></span>
            </Link>
          </motion.div>
        ))}
      </div>
    </Section>
  );
}

/* ---------------------------------------------------------------- Why */
const WHY = [
  { icon: Cpu, t: "Advanced Trading Technology", d: "A market-data gateway with cached fan-out streaming, exchange-session awareness and source labelling on every number." },
  { icon: Workflow, t: "Intelligent Strategy Automation", d: "Strategies built visually, in plain English or in code compile to one versioned, validated rule format." },
  { icon: Microscope, t: "Transparent Backtesting", d: "Deterministic runs with a result hash, Indian charge models and slippage, plus the full trade ledger." },
  { icon: ShieldCheck, t: "Risk-First Architecture", d: "Stop, target and trailing rules per strategy; live order placement stays locked until regulatory and broker approval." },
  { icon: Globe2, t: "Multi-Market Vision", d: "India first — NSE, BSE, NFO, MCX — with global indices, forex and crypto tracked through licensed or official sources." },
  { icon: Eye, t: "Secure Account Management", d: "TOTP two-factor sign-in, role-based access, encrypted broker credentials and a hash-chained audit log." },
];

export function WhyTradingWave() {
  const reduce = useReducedMotion();
  return (
    <Section id="why" className="bg-gradient-to-b from-transparent via-surface/30 to-transparent">
      <SectionHead eyebrow="Why TradingWave" title="Built like infrastructure. Designed for traders." align="center" />
      <div className="mt-14 grid gap-px overflow-hidden rounded-3xl border border-line/60 bg-line/50 sm:grid-cols-2 lg:grid-cols-3">
        {WHY.map((w, i) => (
          <motion.div key={w.t} initial={reduce ? false : { opacity: 0 }} whileInView={{ opacity: 1 }} viewport={{ once: true, margin: "-60px" }} transition={{ duration: 0.8, delay: i * 0.06 }}
            className="group relative bg-bg p-7 transition hover:bg-surface/80">
            <w.icon size={22} className="text-accent transition duration-500 group-hover:scale-110" />
            <h3 className="mt-6 text-base font-semibold tracking-tight">{w.t}</h3>
            <p className="mt-2 text-sm leading-relaxed text-muted">{w.d}</p>
          </motion.div>
        ))}
      </div>
      <p className="mt-5 flex items-center justify-center gap-2 text-center text-xs text-subtle"><GitBranch size={12} /> Each claim maps to a shipped, tested module. Backtests and paper trading are simulations and do not guarantee future results.</p>
    </Section>
  );
}

/* ---------------------------------------------------------------- CTA */
export function FinalCta() {
  return (
    <section className="relative overflow-hidden border-t border-line/50 py-24 md:py-32">
      <div className="absolute inset-0 -z-10 bg-[radial-gradient(60%_70%_at_50%_100%,rgb(var(--accent)/0.18),transparent_70%),radial-gradient(40%_50%_at_20%_0%,rgb(var(--accent-2)/0.14),transparent_70%)]" aria-hidden />
      <div className="grid-bg absolute inset-0 -z-10 opacity-60 [mask-image:radial-gradient(60%_60%_at_50%_60%,black,transparent)]" aria-hidden />
      <div className="mx-auto max-w-4xl px-5 text-center md:px-8">
        <motion.h2 {...reveal} className="text-[clamp(2.2rem,5vw,4rem)] font-semibold leading-[1.04] tracking-[-0.04em]"><span className="text-gradient">Your Trading Journey Starts Here.</span></motion.h2>
        <motion.p {...reveal} className="mx-auto mt-6 max-w-2xl text-base text-muted md:text-lg">Explore the markets, build your strategies and experience a smarter approach to systematic trading.</motion.p>
        <motion.div {...reveal} className="mt-10 flex flex-wrap justify-center gap-3">
          <Link href="/signup" className="btn-primary h-12 px-7 text-[15px]">Create Free Account <ArrowRight size={16} /></Link>
          <Link href="/login" className="btn-ghost h-12 px-7 text-[15px]">Sign In</Link>
        </motion.div>
        <p className="mt-6 text-xs text-subtle">Free plan, no card required · TOTP two-factor available · Works on mobile</p>
      </div>
    </section>
  );
}

export { STATE_LABEL };
