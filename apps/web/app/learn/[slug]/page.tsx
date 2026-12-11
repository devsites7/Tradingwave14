import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft } from "lucide-react";
import { PageShell } from "@/components/site/PageShell";
import { ARTICLES, article } from "@/lib/learn";

export function generateStaticParams() { return ARTICLES.map((a) => ({ slug: a.slug })); }
export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const a = article((await params).slug);
  return a ? { title: a.title, description: a.summary, alternates: { canonical: `/learn/${a.slug}/` }, openGraph: { type: "article", title: a.title, description: a.summary } } : {};
}

export default async function Page({ params }: { params: Promise<{ slug: string }> }) {
  const a = article((await params).slug);
  if (!a) notFound();
  return (
    <PageShell>
      <article className="mx-auto max-w-3xl px-5 py-16 md:py-24">
        <Link href="/learn" className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-fg"><ArrowLeft size={14} /> Learning Academy</Link>
        <div className="mt-8 text-[11px] font-semibold uppercase tracking-[0.18em] text-accent">Education · {a.category} · {a.minutes} min read</div>
        <h1 className="mt-4 text-[clamp(2rem,4.5vw,3.2rem)] font-semibold leading-[1.06] tracking-[-0.035em]">{a.title}</h1>
        <p className="mt-5 text-lg leading-relaxed text-muted">{a.summary}</p>
        <div className="hairline my-10" />
        <div className="space-y-6 text-[16px] leading-[1.75] text-fg/90">
          {a.body.map((b, i) => <section key={i}>{b.h && <h2 className="mb-2 text-xl font-semibold tracking-tight">{b.h}</h2>}<p>{b.p}</p></section>)}
        </div>
        <p className="mt-12 rounded-2xl border border-line p-4 text-xs leading-relaxed text-subtle">This article is general education. It is not investment advice, research or a recommendation to buy or sell any security. Trading involves risk of loss.</p>
      </article>
    </PageShell>
  );
}
