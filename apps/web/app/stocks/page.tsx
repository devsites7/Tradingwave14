import type { Metadata } from "next";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";
import { MarketBoard } from "@/components/market/Board";
import { NIFTY50, NIFTY50_SOURCE } from "@/lib/nifty50";

export const metadata: Metadata = { title: "Indian Stocks", description: "NSE and BSE equities: NIFTY 50 constituents, gainers and losers scanners, exchange sessions and corporate news.", alternates: { canonical: "/stocks/" } };

export default function Page() {
  const industries = [...new Set(NIFTY50.map((r) => r[2]))].sort();
  return (
    <PageShell>
      <PageHero eyebrow="Stocks · NSE & BSE" title="Indian equities, at institutional depth." sub="Scanners over the NIFTY 50 universe, index cards and sessions for NSE and BSE. Prices appear once a licensed exchange feed is connected; the constituent list below is reference data from NSE Indices." />
      <MarketBoard overview={{ only: ["india", "fno"], title: "Indian indices and F&O" }} movers={{ tabs: ["nse-g", "nse-l", "bse-g", "bse-l", "act", "vol", "volat"], title: "NSE & BSE scanners" }} sessions={{ regions: ["india"], title: "NSE · BSE · NFO · MCX sessions" }} news={{ initial: "stocks", title: "Stocks & corporate news" }}>
        <Block eyebrow="Reference data" title="NIFTY 50 constituents" sub={`${NIFTY50.length} companies across ${industries.length} industries. Source: ${NIFTY50_SOURCE.label}, as of ${NIFTY50_SOURCE.asOf}.`}>
          <div className="card-premium overflow-x-auto p-2">
            <table className="table-tw">
              <thead><tr><th>#</th><th>Company</th><th>Symbol</th><th>Industry</th><th className="text-right">LTP</th></tr></thead>
              <tbody>{NIFTY50.map(([s, n, ind], i) => (
                <tr key={s} className="hover:bg-raised/50"><td className="num text-subtle">{i + 1}</td><td className="font-medium">{n}</td><td className="num text-xs text-accent">{s}</td><td className="text-muted">{ind}</td><td className="text-right text-xs text-subtle" title="Awaiting licensed NSE feed">—</td></tr>
              ))}</tbody>
            </table>
          </div>
          <p className="mt-3 text-[11px] text-subtle">LTP shows “—” until a licensed NSE/BSE feed is connected. <a href={NIFTY50_SOURCE.url} className="underline" target="_blank" rel="noopener noreferrer">Constituent source</a>.</p>
        </Block>
      </MarketBoard>
    </PageShell>
  );
}
