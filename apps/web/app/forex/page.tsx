import type { Metadata } from "next";
import { PageHero, PageShell } from "@/components/site/PageShell";
import { MarketBoard } from "@/components/market/Board";

export const metadata: Metadata = { title: "Forex", description: "EUR/USD, GBP/USD, USD/JPY, AUD/USD and USD/INR from the European Central Bank's daily reference rates, with FX session status.", alternates: { canonical: "/forex/" } };

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Forex · 24×5" title="Currencies, from the official reference." sub="Rates shown are the European Central Bank's euro reference rates, published once each TARGET business day around 16:00 CET (crosses derived by Frankfurter). They are delayed reference values, not tradable quotes. In India, residents may trade currency derivatives only on recognised exchanges in permitted pairs." />
      <MarketBoard chart={{ defaultId: "EURUSD", title: "Reference-rate chart", sub: "Daily and weekly timeframes only: ECB reference rates are fixed once per business day." }} overview={{ only: ["fx"], title: "Major pairs" }} sessions={{ regions: ["fx"], title: "FX session" }} news={{ initial: "forex", limit: 6, title: "Forex & central-bank news" }} />
    </PageShell>
  );
}
