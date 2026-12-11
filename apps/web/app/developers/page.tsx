import type { Metadata } from "next";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";
import { API_URL } from "@/lib/api";

export const metadata: Metadata = { title: "Developer Documentation", description: "TradingWave API: public market-data endpoints, WebSocket stream protocol and the authenticated platform API (OpenAPI).", alternates: { canonical: "/developers/" } };

const ENDPOINTS = [
  ["GET", "/market/snapshot?ids=BTCUSD,EURUSD | preset=ticker|overview", "Quotes with status, source, as_of and market session"],
  ["GET", "/market/bars?id=BTCUSD&tf=15m&limit=300&indicators=ema:20,rsi:14", "OHLCV bars (1m, 3m, 5m, 15m, 30m, 1h, 1d, 1w) with server-computed indicators"],
  ["GET", "/market/movers?market=nse|bse|crypto&kind=gainers|losers|active|volume|volatile", "Scanner over a documented universe"],
  ["GET", "/market/sessions", "Exchange states, hours, holidays and next open/close"],
  ["GET", "/market/catalog", "Instruments and which have a configured feed"],
  ["GET", "/news?tags=economy,global", "Attributed headlines (title, link, publisher, time)"],
  ["GET", "/calendar?countries=IN,US&importance=high", "Economic events with previous / forecast / actual"],
  ["WS", "/market/stream", "Send {\"op\":\"subscribe\",\"ids\":[...]}; receive snapshot and quotes messages"],
];

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Developers" title="Developer documentation." sub="Public market-data endpoints need no authentication; the platform API (strategies, backtests, paper trading, brokers, WaveAI, billing) uses bearer tokens. Full reference: OpenAPI." >
        <a href={`${API_URL}/docs`} className="btn-primary h-11 px-5" target="_blank" rel="noopener noreferrer">Open the API reference</a>
      </PageHero>
      <Block title="Market data (public)" sub="Every value carries status: live, delayed, stale, awaiting_feed or offline. Values are null whenever no licensed source answered.">
        <div className="card-premium overflow-x-auto p-2">
          <table className="table-tw"><thead><tr><th>Method</th><th>Path</th><th>Returns</th></tr></thead>
            <tbody>{ENDPOINTS.map(([m, p, d]) => <tr key={p}><td className="num text-xs text-accent">{m}</td><td className="num whitespace-normal text-xs">{p}</td><td className="whitespace-normal text-muted">{d}</td></tr>)}</tbody></table>
        </div>
      </Block>
    </PageShell>
  );
}
