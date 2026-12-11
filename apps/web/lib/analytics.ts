"use client";
/* Consent-gated analytics. Nothing loads unless BOTH an analytics provider is configured at build time
   (NEXT_PUBLIC_ANALYTICS_PROVIDER = "plausible" | "ga4" with NEXT_PUBLIC_ANALYTICS_ID) AND the visitor accepts. */

export type Consent = "granted" | "denied" | null;
const KEY = "tw.consent.analytics";
export const ANALYTICS = {
  provider: (process.env.NEXT_PUBLIC_ANALYTICS_PROVIDER || "").toLowerCase(),
  id: process.env.NEXT_PUBLIC_ANALYTICS_ID || "",
};
export const analyticsConfigured = () => (ANALYTICS.provider === "plausible" || ANALYTICS.provider === "ga4") && !!ANALYTICS.id;

export function getConsent(): Consent {
  try { const v = localStorage.getItem(KEY); return v === "granted" || v === "denied" ? v : null; } catch { return null; }
}
export function setConsent(v: Exclude<Consent, null>) {
  try { localStorage.setItem(KEY, v); } catch { /* ignore */ }
  if (v === "granted") loadAnalytics();
}

let loaded = false;
export function loadAnalytics() {
  if (loaded || typeof document === "undefined" || !analyticsConfigured() || getConsent() !== "granted") return;
  loaded = true;
  const s = document.createElement("script");
  s.defer = true;
  if (ANALYTICS.provider === "plausible") {
    s.src = "https://plausible.io/js/script.js";
    s.setAttribute("data-domain", ANALYTICS.id);
  } else {
    s.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(ANALYTICS.id)}`;
    const w = window as unknown as { dataLayer: unknown[]; gtag: (...a: unknown[]) => void };
    w.dataLayer = w.dataLayer || [];
    w.gtag = function gtag(...a: unknown[]) { w.dataLayer.push(a); };
    w.gtag("js", new Date());
    w.gtag("config", ANALYTICS.id, { anonymize_ip: true });
  }
  document.head.appendChild(s);
}

/** Conversion/event hook. A no-op until analytics is configured and consented. */
export function track(event: string, props?: Record<string, string | number | boolean>) {
  if (!loaded) return;
  const w = window as unknown as { plausible?: (e: string, o?: unknown) => void; gtag?: (...a: unknown[]) => void };
  if (ANALYTICS.provider === "plausible") w.plausible?.(event, props ? { props } : undefined);
  else w.gtag?.("event", event, props);
}
