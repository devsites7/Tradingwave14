import type { Metadata } from "next";
import { PageHero, PageShell, Block } from "@/components/site/PageShell";
import { EconomicCalendar } from "@/components/market/EconomicCalendar";

export const metadata: Metadata = { title: "Economic Calendar", description: "RBI policy, Fed decisions, CPI, WPI, GDP, PMI and employment releases with previous, forecast and actual values, filtered by country and importance, in IST or your time zone.", alternates: { canonical: "/calendar/" } };

export default function Page() {
  return (
    <PageShell>
      <PageHero eyebrow="Economic calendar" title="The events that move markets." sub="Rate decisions, inflation, growth and jobs data from a licensed calendar provider. Times default to IST; switch to UTC, New York, London, Tokyo, Singapore or your own time zone." />
      <Block title="Upcoming and recent events"><EconomicCalendar /></Block>
    </PageShell>
  );
}
