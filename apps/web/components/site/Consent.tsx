"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { analyticsConfigured, getConsent, loadAnalytics, setConsent } from "@/lib/analytics";

/** Renders only when an analytics provider is configured. No tracker is added by default. */
export function ConsentBanner() {
  const [show, setShow] = useState(false);
  useEffect(() => {
    if (!analyticsConfigured()) return;
    const c = getConsent();
    if (c === null) setShow(true); else if (c === "granted") loadAnalytics();
  }, []);
  if (!show) return null;
  return (
    <div role="dialog" aria-live="polite" aria-label="Cookie consent" className="fixed inset-x-3 bottom-3 z-50 mx-auto max-w-xl rounded-2xl border border-line bg-surface/95 p-4 shadow-2xl backdrop-blur-xl md:inset-x-auto md:right-6">
      <p className="text-sm text-muted">We&apos;d like to measure site usage with privacy-friendly analytics. Nothing is loaded unless you agree. <Link href="/legal/cookies" className="text-accent underline">Cookie policy</Link></p>
      <div className="mt-3 flex justify-end gap-2">
        <button className="btn-ghost h-9" onClick={() => { setConsent("denied"); setShow(false); }}>Decline</button>
        <button className="btn-primary h-9" onClick={() => { setConsent("granted"); setShow(false); }}>Accept</button>
      </div>
    </div>
  );
}
