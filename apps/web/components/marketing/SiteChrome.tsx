"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, ChevronDown, Menu, Phone, X } from "lucide-react";
import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/format";
import { FOOTER, MARKET_LINKS, PLATFORM_LINKS, PRIMARY_NAV } from "@/components/site/nav";
import { ConsentBanner } from "@/components/site/Consent";

type MenuKey = "markets" | "platform" | null;

function MegaMenu({ which, onClose }: { which: "markets" | "platform"; onClose: () => void }) {
  const links = which === "markets" ? MARKET_LINKS : PLATFORM_LINKS;
  return (
    <motion.div initial={{ opacity: 0, y: -6, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -6, scale: 0.98 }} transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
      className="absolute left-1/2 top-full z-50 mt-2 w-[min(92vw,640px)] -translate-x-1/2 rounded-2xl border border-line bg-surface/95 p-2 shadow-[0_30px_80px_-20px_rgba(0,0,0,.7)] backdrop-blur-xl">
      <ul className="grid gap-1 sm:grid-cols-2">
        {links.map((l) => (
          <li key={l.href}>
            <Link href={l.href} onClick={onClose} className="group flex items-start gap-3 rounded-xl p-3 transition hover:bg-raised">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-line bg-bg/60 text-accent transition group-hover:border-accent/50"><l.icon size={16} /></span>
              <span><span className="block text-sm font-medium text-fg">{l.label}</span><span className="block text-xs text-subtle">{l.desc}</span></span>
            </Link>
          </li>
        ))}
      </ul>
      <div className="mt-1 flex items-center justify-between rounded-xl bg-raised/50 px-3 py-2.5 text-xs text-muted">
        {which === "markets" ? <>Live, delayed and awaiting-feed data are always labelled.<Link href="/news" onClick={onClose} className="inline-flex items-center gap-1 text-accent">Market news <ArrowRight size={12} /></Link></>
          : <>Algo platform available after sign-up.<Link href="/pricing" onClick={onClose} className="inline-flex items-center gap-1 text-accent">Pricing <ArrowRight size={12} /></Link></>}
      </div>
    </motion.div>
  );
}

export function SiteHeader() {
  const [open, setOpen] = useState(false);
  const [menu, setMenu] = useState<MenuKey>(null);
  const [scrolled, setScrolled] = useState(false);
  const { status } = useAuth();
  const pathname = usePathname() || "/";
  const authed = status === "authed" || status === "offline";
  const closeT = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on(); window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  useEffect(() => { setOpen(false); setMenu(null); }, [pathname]);
  useEffect(() => {
    const k = (e: KeyboardEvent) => { if (e.key === "Escape") { setMenu(null); setOpen(false); } };
    window.addEventListener("keydown", k); return () => window.removeEventListener("keydown", k);
  }, []);
  const enter = (m: MenuKey) => { if (closeT.current) clearTimeout(closeT.current); setMenu(m); };
  const leave = () => { closeT.current = setTimeout(() => setMenu(null), 140); };
  const active = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

  return (
    <header className={cn("sticky top-0 z-40 border-b transition-all duration-300", scrolled ? "border-line/60 bg-bg/80 backdrop-blur-xl" : "border-transparent bg-bg/30 backdrop-blur-md")}>
      <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-4 px-5 md:px-8">
        <Logo />
        <nav aria-label="Primary" className="hidden items-center lg:flex">
          {PRIMARY_NAV.map((n) => (
            <div key={n.href} className={cn("relative", n.wide && "hidden min-[1380px]:block")} onMouseEnter={() => n.menu && enter(n.menu)} onMouseLeave={() => n.menu && leave()}>
              {n.menu ? (
                <button aria-expanded={menu === n.menu} aria-haspopup="true" onClick={() => setMenu(menu === n.menu ? null : n.menu!)}
                  className={cn("group relative flex items-center gap-1 rounded-lg px-2.5 py-2 text-[13px] font-medium transition", active(n.href) || menu === n.menu ? "text-fg" : "text-muted hover:text-fg")}>
                  {n.label} <ChevronDown size={13} className={cn("transition", menu === n.menu && "rotate-180")} />
                </button>
              ) : (
                <Link href={n.href} className={cn("group relative block rounded-lg px-2.5 py-2 text-[13px] font-medium transition", active(n.href) ? "text-fg" : "text-muted hover:text-fg")}>
                  {n.label}
                  <span className={cn("absolute inset-x-2.5 -bottom-px h-px origin-left bg-gradient-to-r from-accent to-accent2 transition-transform duration-300", active(n.href) ? "scale-x-100" : "scale-x-0 group-hover:scale-x-100")} />
                </Link>
              )}
              <AnimatePresence>{n.menu && menu === n.menu && <MegaMenu which={n.menu} onClose={() => setMenu(null)} />}</AnimatePresence>
            </div>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          {authed ? (
            <Link href="/app" className="btn-primary hidden h-9 sm:inline-flex">Open dashboard <ArrowRight size={14} /></Link>
          ) : (
            <>
              <Link href="/login" className="btn hidden h-9 text-muted hover:text-fg sm:inline-flex">Sign In</Link>
              <Link href="/signup" className="btn-primary hidden h-9 sm:inline-flex">Sign Up <ArrowRight size={14} /></Link>
            </>
          )}
          <button className="btn-ghost h-9 w-9 !p-0 lg:hidden" aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} aria-controls="mobile-nav" onClick={() => setOpen(!open)}>
            {open ? <X size={16} /> : <Menu size={16} />}
          </button>
        </div>
      </div>
      <AnimatePresence>
        {open && (
          <motion.nav id="mobile-nav" aria-label="Mobile" initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} transition={{ duration: 0.25 }}
            className="overflow-hidden border-t border-line/60 bg-bg/95 backdrop-blur-xl lg:hidden">
            <div className="max-h-[calc(100vh-4rem)] overflow-y-auto px-5 py-4">
              <div className="label mb-2">Markets</div>
              <ul className="grid grid-cols-2 gap-1">
                {MARKET_LINKS.map((l) => <li key={l.href}><Link href={l.href} className="flex items-center gap-2 rounded-lg px-2 py-2 text-sm hover:bg-raised"><l.icon size={14} className="text-accent" />{l.label}</Link></li>)}
              </ul>
              <div className="label mb-2 mt-4">Platform</div>
              <ul className="grid grid-cols-2 gap-1">
                {[{ href: "/platform", label: "Platform overview" }, ...PLATFORM_LINKS, { href: "/pricing", label: "Pricing" }].map((l) => <li key={l.href}><Link href={l.href} className="block rounded-lg px-2 py-2 text-sm hover:bg-raised">{l.label}</Link></li>)}
              </ul>
              <ul className="mt-4 flex flex-wrap gap-1 border-t border-line/60 pt-3">
                {[["/", "Home"], ["/news", "Market News"], ["/about", "About Us"], ["/contact", "Contact"]].map(([h, l]) => <li key={h}><Link href={h} className="block rounded-lg px-2 py-2 text-sm text-muted hover:bg-raised">{l}</Link></li>)}
              </ul>
              <div className="mt-4 flex gap-2">
                {authed ? <Link href="/app" className="btn-primary h-11 flex-1">Open dashboard</Link> : <>
                  <Link href="/login" className="btn-ghost h-11 flex-1">Sign In</Link>
                  <Link href="/signup" className="btn-primary h-11 flex-1">Sign Up</Link></>}
              </div>
            </div>
          </motion.nav>
        )}
      </AnimatePresence>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="relative border-t border-line/60 bg-surface/30">
      <div className="hairline absolute inset-x-0 top-0" aria-hidden />
      <div className="mx-auto max-w-[1440px] px-5 py-16 md:px-8">
        <div className="grid gap-12 lg:grid-cols-[1.3fr_3fr]">
          <div>
            <Logo />
            <p className="mt-4 max-w-xs text-sm leading-relaxed text-muted"><span className="font-medium text-fg">Trade Smarter. Automate Better.</span><br />Market intelligence and systematic-trading technology, built in India.</p>
            <div className="mt-6">
              <div className="label mb-2">Contact</div>
              <a href="tel:+919019088160" className="num inline-flex items-center gap-2 text-sm text-fg transition hover:text-accent"><Phone size={14} className="text-accent" /> +91 901 908 8160</a>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-8 sm:grid-cols-3 lg:grid-cols-5">
            {FOOTER.map((col) => (
              <div key={col.title}>
                <div className="label mb-4">{col.title}</div>
                <ul className="space-y-2.5 text-sm text-muted">
                  {col.links.map(([l, href]) => <li key={href}><Link href={href} className="transition hover:text-fg">{l}</Link></li>)}
                </ul>
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="border-t border-line/60">
        <div className="mx-auto flex max-w-[1440px] flex-col gap-3 px-5 py-6 text-xs leading-relaxed text-subtle md:flex-row md:justify-between md:px-8">
          <p>© {new Date().getFullYear()} TradingWave. All rights reserved. Market data is shown with its source, status and time; it is not an offer or advice. Trading in securities and derivatives involves risk of loss.</p>
          <p className="shrink-0">Live trading is subject to eligibility, regulatory and broker approval.</p>
        </div>
      </div>
      <ConsentBanner />
    </footer>
  );
}
