import type { Metadata } from "next";
import { Mail, Phone } from "lucide-react";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";

export const metadata: Metadata = { title: "Contact", description: "Contact TradingWave by phone or email.", alternates: { canonical: "/contact/" } };

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Contact" title="Talk to TradingWave." sub="Questions about the platform, plans, data or partnerships — call or write and we will get back to you." />
      <Block title="Reach us">
        <div className="grid gap-4 md:grid-cols-3">
          <a href="tel:+919019088160" className="card-premium hoverable p-6"><Phone className="text-accent" size={20} /><div className="label mt-4">Phone</div><div className="num mt-1 text-lg font-semibold">+91 901 908 8160</div></a>
          <a href="mailto:sales@tradingwave.in" className="card-premium hoverable p-6"><Mail className="text-accent" size={20} /><div className="label mt-4">Sales & institutional</div><div className="mt-1 text-lg font-semibold">sales@tradingwave.in</div></a>
          <a href="mailto:billing@tradingwave.in" className="card-premium hoverable p-6"><Mail className="text-accent" size={20} /><div className="label mt-4">Billing</div><div className="mt-1 text-lg font-semibold">billing@tradingwave.in</div></a>
        </div>
        <p className="mt-6 text-xs text-subtle">We cannot give investment advice or recommendations by phone or email.</p>
      </Block>
    </PageShell>
  );
}
