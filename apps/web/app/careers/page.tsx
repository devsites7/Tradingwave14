import type { Metadata } from "next";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";

export const metadata: Metadata = { title: "Careers", description: "Careers at TradingWave.", alternates: { canonical: "/careers/" } };

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Careers" title="Build serious market technology." sub="We work on market-data infrastructure, deterministic simulation, broker integrations, AI safety and premium product design." />
      <Block title="Open roles">
        <div className="card-premium p-6 text-sm text-muted">No roles are listed on the site right now. If you would like to be considered for future openings, call <a className="num text-accent" href="tel:+919019088160">+91 901 908 8160</a> or write to <a className="text-accent" href="mailto:sales@tradingwave.in?subject=Careers">sales@tradingwave.in</a> with “Careers” in the subject.</div>
      </Block>
    </PageShell>
  );
}
