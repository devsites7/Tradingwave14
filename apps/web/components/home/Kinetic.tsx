"use client";
import { AnimatePresence, motion, useInView, useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/format";

const EASE = [0.22, 1, 0.36, 1] as const;

/** Masked line reveal: each word rises out of its own clipping box, staggered. */
export function SplitReveal({ lines, className, delay = 0, as: Tag = "h1", accentLast = false }: { lines: string[]; className?: string; delay?: number; as?: "h1" | "h2"; accentLast?: boolean }) {
  const reduce = useReducedMotion();
  let w = 0;
  return (
    <Tag className={className} aria-label={lines.join(" ")}>
      {lines.map((line, li) => (
        <span key={li} className="block" aria-hidden>
          {line.split(" ").map((word, wi, arr) => {
            const i = w++;
            const accent = accentLast && li === lines.length - 1 && wi === arr.length - 1;
            return (
              <span key={wi} className="inline-block overflow-hidden pb-[0.12em] align-top" style={{ marginRight: wi < arr.length - 1 ? "0.26em" : 0 }}>
                <motion.span className={cn("inline-block will-change-transform", accent && "text-gradient-accent")}
                  initial={reduce ? false : { y: "110%", rotate: 4, opacity: 0 }} animate={{ y: "0%", rotate: 0, opacity: 1 }}
                  transition={{ duration: 0.9, ease: EASE, delay: delay + i * 0.075 }}>{word}</motion.span>
              </span>
            );
          })}
        </span>
      ))}
    </Tag>
  );
}

/** Words that swap vertically inside a fixed mask. */
export function RotatingWords({ words, interval = 2200, className }: { words: string[]; interval?: number; className?: string }) {
  const [i, setI] = useState(0);
  const reduce = useReducedMotion();
  useEffect(() => { if (reduce) return; const t = setInterval(() => setI((n) => (n + 1) % words.length), interval); return () => clearInterval(t); }, [words.length, interval, reduce]);
  return (
    <span className={cn("relative inline-flex h-[1.4em] overflow-hidden align-bottom leading-[1.4em]", className)} aria-live="off">
      <AnimatePresence mode="popLayout" initial={false}>
        <motion.span key={words[i]} className="inline-block whitespace-nowrap" initial={{ y: "100%", opacity: 0 }} animate={{ y: "0%", opacity: 1 }} exit={{ y: "-100%", opacity: 0 }}
          transition={{ duration: 0.5, ease: EASE }}>{words[i]}</motion.span>
      </AnimatePresence>
    </span>
  );
}

/** Rolling-digit counter for factual counts (e.g. exchanges tracked). */
export function CountUp({ to, className, suffix = "" }: { to: number; className?: string; suffix?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true, margin: "-40px" });
  const reduce = useReducedMotion();
  const [v, setV] = useState(reduce ? to : 0);
  useEffect(() => {
    if (!inView || reduce) { if (reduce) setV(to); return; }
    let raf = 0; const t0 = performance.now();
    const step = (t: number) => { const k = Math.min(1, (t - t0) / 1200); setV(Math.round(to * (1 - Math.pow(1 - k, 3)))); if (k < 1) raf = requestAnimationFrame(step); };
    raf = requestAnimationFrame(step); return () => cancelAnimationFrame(raf);
  }, [inView, to, reduce]);
  return <span ref={ref} className={cn("num", className)}>{v}{suffix}</span>;
}

export const reveal = {
  initial: { opacity: 0, y: 18, filter: "blur(6px)" },
  whileInView: { opacity: 1, y: 0, filter: "blur(0px)" },
  viewport: { once: true, margin: "-80px" },
  transition: { duration: 0.7, ease: EASE },
} as const;

/** Section heading with eyebrow + masked reveal on scroll. */
export function SectionHead({ eyebrow, title, sub, align = "left", action }: { eyebrow: string; title: string; sub?: string; align?: "left" | "center"; action?: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const inView = useInView(ref, { once: true, margin: "-80px" });
  const reduce = useReducedMotion();
  return (
    <div ref={ref} className={cn("flex flex-col gap-5 md:flex-row md:items-end md:justify-between", align === "center" && "items-center text-center md:flex-col md:items-center")}>
      <div className={cn("max-w-3xl", align === "center" && "mx-auto")}>
        <motion.div className="inline-flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.2em] text-accent" initial={reduce ? false : { opacity: 0, x: -8 }} animate={inView ? { opacity: 1, x: 0 } : {}} transition={{ duration: 0.6, ease: EASE }}>
          <span className="h-px w-6 bg-accent" aria-hidden />{eyebrow}
        </motion.div>
        <h2 className="mt-4 text-[clamp(1.9rem,3.6vw,3rem)] font-semibold leading-[1.06] tracking-[-0.035em]">
          <span className="block overflow-hidden pb-[0.1em]">
            <motion.span className="block" initial={reduce ? false : { y: "105%" }} animate={inView ? { y: "0%" } : {}} transition={{ duration: 0.9, ease: EASE, delay: 0.05 }}>{title}</motion.span>
          </span>
        </h2>
        {sub && <motion.p className="mt-4 max-w-2xl text-base leading-relaxed text-muted md:text-lg" initial={reduce ? false : { opacity: 0, y: 10 }} animate={inView ? { opacity: 1, y: 0 } : {}} transition={{ duration: 0.7, ease: EASE, delay: 0.2 }}>{sub}</motion.p>}
      </div>
      {action}
    </div>
  );
}
