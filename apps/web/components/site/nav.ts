import {
  BarChart3, Bitcoin, Blocks, BookOpen, CalendarDays, CandlestickChart, Coins, FlaskConical, Gem, Globe2, Layers, LineChart, Newspaper,
  PlugZap, ShieldCheck, Sparkles, Wallet,
} from "lucide-react";

export const MARKET_LINKS = [
  { href: "/markets", label: "Markets overview", desc: "Global dashboard, sessions and movers", icon: BarChart3 },
  { href: "/stocks", label: "Stocks", desc: "NSE & BSE equities, NIFTY 50 universe", icon: LineChart },
  { href: "/derivatives", label: "Derivatives", desc: "Index & stock F&O on NFO", icon: Layers },
  { href: "/commodities", label: "Commodities", desc: "MCX gold, silver, crude", icon: Gem },
  { href: "/global-markets", label: "Global Markets", desc: "US, Europe, Asia-Pacific indices", icon: Globe2 },
  { href: "/crypto", label: "Crypto", desc: "Live BTC, ETH, SOL, XRP", icon: Bitcoin },
  { href: "/forex", label: "Forex", desc: "ECB reference rates & majors", icon: Coins },
  { href: "/calendar", label: "Economic Calendar", desc: "RBI, Fed, CPI, GDP, PMI", icon: CalendarDays },
];

export const PLATFORM_LINKS = [
  { href: "/platform/strategy-builder", label: "Visual Strategy Builder", desc: "Rules as blocks, plain English or code", icon: Blocks },
  { href: "/platform/ai-strategy", label: "AI Strategy Creation", desc: "WaveAI drafts rules you approve", icon: Sparkles },
  { href: "/platform/backtesting", label: "Advanced Backtesting", desc: "Deterministic, with Indian charges", icon: FlaskConical },
  { href: "/platform/paper-trading", label: "Paper Trading", desc: "Rehearse with virtual capital", icon: Wallet },
  { href: "/platform/brokers", label: "Multi-Broker Integration", desc: "Angel One read-only today", icon: PlugZap },
  { href: "/platform/risk-management", label: "Advanced Risk Management", desc: "Exits, risk sizing, MFA, audit trail", icon: ShieldCheck },
];

export const PRIMARY_NAV: { href: string; label: string; menu?: "markets" | "platform"; wide?: boolean }[] = [
  { href: "/", label: "Home" },
  { href: "/markets", label: "Markets", menu: "markets" },
  { href: "/stocks", label: "Stocks", wide: true },
  { href: "/derivatives", label: "Derivatives", wide: true },
  { href: "/commodities", label: "Commodities", wide: true },
  { href: "/global-markets", label: "Global Markets", wide: true },
  { href: "/crypto", label: "Crypto", wide: true },
  { href: "/forex", label: "Forex", wide: true },
  { href: "/news", label: "Market News" },
  { href: "/platform", label: "Platform", menu: "platform" },
  { href: "/about", label: "About Us" },
];

export const FOOTER: { title: string; links: [string, string][] }[] = [
  { title: "Company", links: [["About TradingWave", "/about"], ["Contact", "/contact"], ["Careers", "/careers"], ["Blog", "/blog"]] },
  { title: "Markets", links: [["Indian Markets", "/stocks"], ["Global Markets", "/global-markets"], ["Forex", "/forex"], ["Crypto", "/crypto"], ["Commodities", "/commodities"]] },
  { title: "Platform", links: [["Strategy Builder", "/platform/strategy-builder"], ["Backtesting", "/platform/backtesting"], ["Paper Trading", "/platform/paper-trading"], ["WaveAI", "/platform/ai-strategy"], ["Broker Integrations", "/platform/brokers"], ["Pricing", "/pricing"]] },
  { title: "Resources", links: [["Learning Academy", "/learn"], ["Market News", "/news"], ["Economic Calendar", "/calendar"], ["Developer Documentation", "/developers"], ["FAQs", "/faq"]] },
  { title: "Legal", links: [["Terms and Conditions", "/legal/terms"], ["Privacy Policy", "/legal/privacy"], ["Risk Disclosure", "/legal/risk-disclosure"], ["Regulatory Disclosures", "/legal/regulatory"], ["Cookie Policy", "/legal/cookies"]] },
];

export const Icons = { BookOpen, Newspaper, CandlestickChart };
