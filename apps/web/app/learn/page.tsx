import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";
import { ARTICLES } from "@/lib/learn";

export const metadata: Metadata = { title: "Learning Academy", description: "Education on technical indicators, derivatives, risk management, backtesting and global market hours. Education only — not advice.", alternates: { canonical: "/learn/" } };

export default function Page() {
  const cats = [...new Set(ARTICLES.map((a) => a.category))];
  return (
    <PageShell>
      <PageHero eyebrow="Learning Academy" title="Learn how markets — and the tools — really work." sub="Plain-language education on indicators, derivatives, risk and systematic trading. Education only: no recommendations, no price targets." />
      {cats.map((c) => (
        <Block key={c} title={c}>
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {ARTICLES.filter((a) => a.category === c).map((a) => (
              <Link key={a.slug} href={`/learn/${a.slug}`} className="card-premium hoverable group p-6">
                <div className="flex items-center justify-between text-[11px] uppercase tracking-wider text-subtle"><span>Education · {a.minutes} min</span><ArrowUpRight size={15} className="text-accent transition group-hover:-translate-y-0.5 group-hover:translate-x-0.5" /></div>
                <h3 className="mt-3 text-lg font-semibold tracking-tight">{a.title}</h3><p className="mt-2 text-sm leading-relaxed text-muted">{a.summary}</p>
              </Link>
            ))}
          </div>
        </Block>
      ))}
    </PageShell>
  );
}
