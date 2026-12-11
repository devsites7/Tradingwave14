import type { Metadata } from "next";
import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";
import { ARTICLES } from "@/lib/learn";

export const metadata: Metadata = { title: "Blog", description: "Product notes and education from TradingWave.", alternates: { canonical: "/blog/" } };

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Blog" title="Notes from the TradingWave team." sub="Product updates will be published here. Until the first post, our education articles live in the Learning Academy." />
      <Block title="From the Learning Academy">
        <div className="grid gap-4 md:grid-cols-3">
          {ARTICLES.slice(0, 6).map((a) => <Link key={a.slug} href={`/learn/${a.slug}`} className="card-premium hoverable p-5"><div className="label">{a.category}</div><h3 className="mt-2 font-semibold">{a.title}</h3><p className="mt-2 text-sm text-muted">{a.summary}</p><ArrowUpRight size={16} className="mt-3 text-accent" /></Link>)}
        </div>
      </Block>
    </PageShell>
  );
}
