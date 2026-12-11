import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { PageShell } from "@/components/site/PageShell";

const DOCS: Record<string, { title: string; draft: boolean; body: { h: string; p: string }[] }> = {
  terms: { title: "Terms and Conditions", draft: true, body: [
    { h: "Status", p: "These are summary terms while the full Terms of Service are finalised with legal counsel. By creating an account you agree to use TradingWave lawfully and for your own account." },
    { h: "Service", p: "TradingWave provides market information, strategy tools, backtesting, paper trading and read-only broker linking. It does not provide investment advice or execute live orders." },
    { h: "Data", p: "Market data is provided by the third-party sources named beside it, for information only, without warranty of accuracy or timeliness." },
    { h: "Plans", p: "Paid plans, trials, renewals, GST and refunds work as described on the Pricing page and in Plan & billing." },
  ] },
  privacy: { title: "Privacy Policy", draft: true, body: [
    { h: "Status", p: "Summary while the full policy is finalised under India's Digital Personal Data Protection Act, 2023." },
    { h: "What we collect", p: "Account details (name, email), security settings, the strategies and runs you create, billing records, and broker-account data you choose to link. Broker credentials are encrypted." },
    { h: "What we do not do", p: "We do not sell personal data. Analytics, if enabled, load only after you consent." },
    { h: "AI", p: "Personal data is redacted before any request reaches an AI provider." },
  ] },
  "risk-disclosure": { title: "Risk Disclosure", draft: false, body: [
    { h: "Trading involves risk", p: "Investing and trading in securities, derivatives, commodities, currencies and crypto assets involves risk of loss, which can exceed your initial investment in leveraged products." },
    { h: "Derivatives", p: "SEBI's studies of individual traders in equity F&O have found that a large majority incurred net losses. Understand margin, leverage and the worst case before trading derivatives." },
    { h: "Simulations", p: "Backtests and paper trading are simulations. Past or simulated performance does not guarantee future results." },
    { h: "Information, not advice", p: "Market data, news, education and WaveAI output on TradingWave are information only and not investment advice, research or a recommendation." },
    { h: "Live trading", p: "Live trading is not available. When introduced it will be subject to eligibility, SEBI regulations, exchange approval and broker approval." },
  ] },
  regulatory: { title: "Regulatory Disclosures", draft: false, body: [
    { h: "Registration", p: "TradingWave is a technology platform. It is not a stock broker, investment adviser or research analyst and does not hold client funds or securities." },
    { h: "Algorithmic trading", p: "Live algorithmic order execution will be offered only through SEBI-registered brokers in line with the SEBI framework for retail participation in algorithmic trading and the exchanges' procedures, after approval." },
    { h: "Research", p: "TradingWave does not publish research or recommendations. Any future research content will come only from SEBI-registered Research Analysts and will display their registration details." },
    { h: "Market data", p: "Exchange data is displayed only under licences from the relevant exchanges or authorised vendors. Where no licence is in place, no data is shown." },
  ] },
  cookies: { title: "Cookie Policy", draft: false, body: [
    { h: "Essential storage", p: "We use your browser's local storage for your session token, theme, watchlist and consent choice. These are needed for the site to work and are not used for tracking." },
    { h: "Analytics", p: "No analytics or advertising trackers are loaded by default. If analytics is enabled in future, it loads only after you accept the consent banner, and you can decline." },
  ] },
};

export function generateStaticParams() { return Object.keys(DOCS).map((doc) => ({ doc })); }
export async function generateMetadata({ params }: { params: Promise<{ doc: string }> }): Promise<Metadata> {
  const d = DOCS[(await params).doc];
  return d ? { title: d.title, alternates: { canonical: `/legal/${(await params).doc}/` } } : {};
}

export default async function Page({ params }: { params: Promise<{ doc: string }> }) {
  const d = DOCS[(await params).doc];
  if (!d) notFound();
  return (
    <PageShell>
      <article className="mx-auto max-w-3xl px-5 py-16 md:py-24">
        <div className="label">Legal</div>
        <h1 className="mt-3 text-4xl font-semibold tracking-tight">{d.title}</h1>
        {d.draft && <p className="mt-4 rounded-xl border border-warn/30 bg-warn/5 p-3 text-xs text-muted">Summary version — the full document is being finalised with legal counsel.</p>}
        <div className="mt-10 space-y-8">{d.body.map((b) => <section key={b.h}><h2 className="text-lg font-semibold">{b.h}</h2><p className="mt-2 leading-relaxed text-muted">{b.p}</p></section>)}</div>
      </article>
    </PageShell>
  );
}
