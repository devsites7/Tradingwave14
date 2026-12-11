import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, ArrowRight, CheckCircle2, Clock } from "lucide-react";
import { PageHero, PageShell } from "@/components/site/PageShell";
import { FEATURES, feature } from "@/lib/features";

export function generateStaticParams() { return FEATURES.map((f) => ({ slug: f.slug })); }

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const f = feature((await params).slug);
  return f ? { title: f.title, description: f.lead, alternates: { canonical: `/platform/${f.slug}/` }, openGraph: { title: `${f.title} · TradingWave`, description: f.lead } } : {};
}

export default async function FeaturePage({ params }: { params: Promise<{ slug: string }> }) {
  const f = feature((await params).slug);
  if (!f) notFound();
  const others = FEATURES.filter((x) => x.slug !== f.slug);
  return (
    <PageShell>
      <PageHero eyebrow={`Platform · ${f.eyebrow}`} title={f.title} sub={f.lead}>
        <div className="flex flex-wrap items-center gap-3">
          <Link href="/signup" className="btn-primary h-11 px-5">Create Free Account <ArrowRight size={15} /></Link>
          <Link href={`/login?next=${encodeURIComponent(f.appHref)}`} className="btn-ghost h-11 px-5">{f.appLabel}</Link>
          <span className="chip !border-accent/40 !text-accent">{f.status}</span>
        </div>
      </PageHero>
      <section className="mx-auto grid max-w-[1440px] gap-10 px-5 py-16 md:px-8 lg:grid-cols-[1.6fr_1fr]">
        <div>
          <div className="label">What you get today</div>
          <ul className="mt-5 grid gap-3 sm:grid-cols-2">
            {f.shipped.map((s) => (
              <li key={s.t} className="card-premium p-5">
                <CheckCircle2 size={18} className="text-accent" />
                <h2 className="mt-3 font-semibold tracking-tight">{s.t}</h2>
                <p className="mt-1.5 text-sm leading-relaxed text-muted">{s.d}</p>
              </li>
            ))}
          </ul>
          {f.planned && (
            <div className="mt-8 rounded-2xl border border-dashed border-line p-5">
              <div className="label flex items-center gap-2"><Clock size={12} /> Planned</div>
              <ul className="mt-3 space-y-2 text-sm text-muted">{f.planned.map((p) => <li key={p}>— {p}</li>)}</ul>
            </div>
          )}
        </div>
        <aside className="space-y-5">
          <div className="card-premium p-6">
            <div className="label">How it works</div>
            <ol className="mt-4 space-y-4">
              {f.steps.map((s, i) => (
                <li key={s} className="flex gap-3"><span className="num grid h-7 w-7 shrink-0 place-items-center rounded-full border border-accent/40 text-xs text-accent">{i + 1}</span><span className="pt-1 text-sm">{s}</span></li>
              ))}
            </ol>
          </div>
          {f.note && <p className="rounded-2xl border border-warn/30 bg-warn/5 p-4 text-xs leading-relaxed text-muted">{f.note}</p>}
          <Link href="/platform" className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-fg"><ArrowLeft size={14} /> Platform overview</Link>
        </aside>
      </section>
      <section className="border-t border-line/50 py-14">
        <div className="mx-auto max-w-[1440px] px-5 md:px-8">
          <div className="label">More of the platform</div>
          <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {others.map((o) => <Link key={o.slug} href={`/platform/${o.slug}`} className="card-premium hoverable p-4 text-sm font-medium">{o.title}<ArrowRight size={14} className="mt-3 text-accent" /></Link>)}
          </div>
        </div>
      </section>
    </PageShell>
  );
}
