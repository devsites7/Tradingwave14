import type { Metadata } from "next";
import { PlatformOverview } from "@/components/marketing/PlatformOverview";

export const metadata: Metadata = {
  title: "Platform",
  description: "The TradingWave algorithmic-trading platform: visual, AI and code strategy builders, deterministic backtesting with Indian charges, paper trading, read-only broker linking and risk controls.",
  alternates: { canonical: "/platform/" },
};

export default function Page() { return <PlatformOverview />; }
