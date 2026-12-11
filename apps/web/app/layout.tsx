import type { Metadata, Viewport } from "next";
import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";
import "./globals.css";
import { Providers } from "./providers";
import { themeInitScript } from "@/lib/theme";
import { SITE_NAME, SITE_URL, TAGLINE } from "@/lib/site";

const DESCRIPTION = "Navigate Markets. Trade With Intelligence. Global market dashboard for Indian and world markets — live crypto, ECB forex reference rates, exchange sessions, news and economic calendar — plus algorithmic strategy building, backtesting and paper trading.";

export const metadata: Metadata = {
  metadataBase: new URL(`${SITE_URL}/`),
  title: { default: `${SITE_NAME} — Navigate Markets. Trade With Intelligence.`, template: `%s · ${SITE_NAME}` },
  description: DESCRIPTION,
  applicationName: SITE_NAME,
  keywords: ["NIFTY 50", "SENSEX", "stock market India", "market dashboard", "algorithmic trading", "backtesting", "paper trading", "crypto prices", "forex", "economic calendar"],
  openGraph: { type: "website", siteName: SITE_NAME, title: `${SITE_NAME} — ${TAGLINE}`, description: DESCRIPTION, url: `${SITE_URL}/`, locale: "en_IN", images: [{ url: `${SITE_URL}/og.png`, width: 1200, height: 630, alt: "TradingWave — Navigate Markets. Trade With Intelligence." }] },
  twitter: { card: "summary_large_image", title: `${SITE_NAME} — ${TAGLINE}`, description: DESCRIPTION, images: [`${SITE_URL}/og.png`] },
  robots: { index: true, follow: true },
  icons: { icon: [{ url: `${process.env.NEXT_PUBLIC_BASE_PATH || ""}/icon.svg`, type: "image/svg+xml" }] },
};
export const viewport: Viewport = {
  themeColor: [{ media: "(prefers-color-scheme: dark)", color: "#040916" }, { media: "(prefers-color-scheme: light)", color: "#F6F8FB" }],
};

const jsonLd = {
  "@context": "https://schema.org",
  "@graph": [
    { "@type": "Organization", "@id": `${SITE_URL}/#org`, name: SITE_NAME, slogan: TAGLINE, url: `${SITE_URL}/`, logo: `${SITE_URL}/icon.svg`,
      contactPoint: [{ "@type": "ContactPoint", telephone: "+91-90190-88160", contactType: "customer support", areaServed: "IN", availableLanguage: ["en"] }] },
    { "@type": "WebSite", "@id": `${SITE_URL}/#website`, url: `${SITE_URL}/`, name: SITE_NAME, description: DESCRIPTION, publisher: { "@id": `${SITE_URL}/#org` }, inLanguage: "en-IN" },
  ],
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-IN" className={`dark ${GeistSans.variable} ${GeistMono.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInitScript }} />
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
        <link rel="preconnect" href={(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/api\/v1\/?$/, "")} crossOrigin="" />
      </head>
      <body className="min-h-screen font-sans">
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[100] focus:rounded-lg focus:bg-accent focus:px-3 focus:py-2 focus:text-bg">Skip to content</a>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
