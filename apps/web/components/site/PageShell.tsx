import { SiteFooter, SiteHeader } from "@/components/marketing/SiteChrome";

export function PageShell({ children }: { children: React.ReactNode }) {
  return (<><SiteHeader /><main id="main">{children}</main><SiteFooter /></>);
}

export function PageHero({ eyebrow, title, sub, children }: { eyebrow: string; title: string; sub?: string; children?: React.ReactNode }) {
  return (
    <section className="relative overflow-hidden border-b border-line/50">
      <div className="absolute inset-0 -z-10 bg-[radial-gradient(70%_80%_at_50%_-20%,rgb(var(--accent-2)/0.14),transparent_60%)]" aria-hidden />
      <div className="grid-bg absolute inset-0 -z-10 [mask-image:radial-gradient(70%_70%_at_50%_0%,black,transparent)]" aria-hidden />
      <div className="mx-auto max-w-[1440px] px-5 pb-12 pt-14 md:px-8 md:pb-16 md:pt-20">
        <div className="inline-flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.2em] text-accent animate-fade-up"><span className="h-px w-6 bg-accent" />{eyebrow}</div>
        <h1 className="mt-4 max-w-4xl text-[clamp(2.2rem,5vw,3.8rem)] font-semibold leading-[1.04] tracking-[-0.04em] animate-fade-up [animation-delay:80ms]">{title}</h1>
        {sub && <p className="mt-5 max-w-2xl text-base leading-relaxed text-muted md:text-lg animate-fade-up [animation-delay:160ms]">{sub}</p>}
        {children && <div className="mt-8 animate-fade-up [animation-delay:240ms]">{children}</div>}
      </div>
    </section>
  );
}

export function Block({ eyebrow, title, sub, children, id }: { eyebrow?: string; title: string; sub?: string; children: React.ReactNode; id?: string }) {
  return (
    <section id={id} className="scroll-mt-20 border-b border-line/40 py-14 md:py-20">
      <div className="mx-auto max-w-[1440px] px-5 md:px-8">
        {eyebrow && <div className="label">{eyebrow}</div>}
        <h2 className="mt-2 text-2xl font-semibold tracking-tight md:text-3xl">{title}</h2>
        {sub && <p className="mt-2 max-w-3xl text-sm leading-relaxed text-muted md:text-base">{sub}</p>}
        <div className="mt-8">{children}</div>
      </div>
    </section>
  );
}
