"use client";
import { useEffect, useState } from "react";
import { RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import { api, type MarketProviderRow } from "@/lib/api";
import { useAsync } from "@/lib/useAsync";
import { cn, dt } from "@/lib/format";
import { Card, ErrorBox, Loading, PageHeader, Stat, StatusDot } from "@/components/ui";
import { ReasonDialog } from "@/components/admin/ReasonDialog";

const PERM: Record<string, { label: string; tone: string }> = {
  not_required: { label: "Free public data · attribution", tone: "text-up" },
  documented: { label: "Permission documented", tone: "text-up" },
  not_documented: { label: "Permission NOT documented", tone: "text-warn" },
  private_only: { label: "Private broker feed · never public", tone: "text-down" },
};
const ts = (v: number | null | undefined) => (v ? dt(v) : "—");

function conn(p: MarketProviderRow): { status: string; text: string } {
  if (!p.configured) return { status: "not_configured", text: p.requires_key ? "Not configured" : "Idle" };
  if (!p.enabled) return { status: "not_configured", text: "Disabled by admin" };
  if (!p.permission.satisfied) return { status: "degraded", text: "Blocked: no public-display permission" };
  if (p.stream) return { status: p.stream.healthy ? "ok" : p.stream.state === "idle" ? "not_configured" : "degraded", text: `Stream ${p.stream.state}` };
  return { status: p.state === "ok" ? "ok" : p.state === "backoff" ? "degraded" : "not_configured", text: p.state === "ok" ? "Connected" : p.state === "backoff" ? "Backing off" : "Idle (on demand)" };
}

export default function AdminMarketData() {
  const res = useAsync(() => api.admin.marketProviders());
  const reload = res.reload;
  useEffect(() => { const t = setInterval(reload, 15_000); return () => clearInterval(t); }, [reload]);
  const [pick, setPick] = useState<MarketProviderRow | null>(null);
  const d = res.data;
  const live = d?.providers.filter((p) => p.public && p.configured) ?? [];
  return (
    <>
      <PageHeader eyebrow="Admin" title="Market data administration"
        subtitle="Every provider, its connection and its right to feed public visitors. A provider can only be enabled for public display once its commercial-use and public-display permission is documented in deployment configuration."
        actions={<button className="btn-ghost" onClick={reload} disabled={res.loading}><RefreshCw size={14} className={res.loading ? "animate-spin" : ""} /> Refresh</button>} />
      {!d && res.loading ? <Loading /> : res.error || !d ? <ErrorBox message={res.error ?? "Unavailable"} onRetry={reload} /> : (<>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Public providers active" value={live.length} sub={live.map((p) => p.label).join(", ") || "none"} />
          <Stat label="Stream visitors" value={d.stream.clients} sub={`${d.stream.subscribed_ids} instruments subscribed`} />
          <Stat label="Shared cache" value={d.cache} sub={d.cache === "redis" ? "shared across workers" : "single instance"} />
          <Stat label="Paid subscriptions" value="None" sub="No paid feed is activated without owner approval" />
        </div>
        <Card className="mt-4" title="Providers">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1100px] text-left text-xs">
              <thead className="text-[10px] uppercase tracking-wider text-subtle">
                <tr>{["Provider", "Connection", "API auth", "Exchange coverage", "Last success", "Avg latency", "Reconnects", "Errors", "Rate limit", "Commercial / public display", "Public"].map((h) => <th key={h} className="px-2 py-2 font-medium">{h}</th>)}</tr>
              </thead>
              <tbody className="divide-y divide-line/50">
                {d.providers.map((p) => {
                  const c = conn(p);
                  const perm = PERM[p.permission.basis];
                  return (
                    <tr key={p.name} className="align-top">
                      <td className="px-2 py-2.5"><div className="text-sm font-medium">{p.label}</div><div className="text-subtle">{p.plan}</div></td>
                      <td className="px-2 py-2.5"><span className="inline-flex items-center gap-1.5"><StatusDot status={c.status} /> {c.text}</span>
                        {(p.stream?.last_error || p.last_error) && <div className="mt-1 max-w-[200px] truncate text-down" title={p.stream?.last_error ?? p.last_error ?? ""}>{p.stream?.last_error ?? p.last_error}</div>}</td>
                      <td className="px-2 py-2.5">{p.auth === "not_required" ? "No key needed" : p.auth === "configured" ? "Key configured" : "Key missing"}</td>
                      <td className="px-2 py-2.5">{p.coverage.join(", ")}</td>
                      <td className="num px-2 py-2.5">{ts(p.stream?.last_message ?? p.last_success)}</td>
                      <td className="num px-2 py-2.5">{(p.stream?.latency_ms_avg ?? p.latency_ms_avg) != null ? `${p.stream?.latency_ms_avg ?? p.latency_ms_avg} ms` : "—"}</td>
                      <td className="num px-2 py-2.5">{p.stream ? `${p.stream.reconnects} (${p.stream.heartbeat_timeouts} heartbeat)` : "—"}</td>
                      <td className="num px-2 py-2.5">{p.errors_total + (p.stream?.errors ?? 0)}</td>
                      <td className="px-2 py-2.5">{p.rate_limited ? <span className="text-warn">Limited until {ts(p.rate_limited_until)}</span> : `OK${p.rate_limit_hits ? ` · ${p.rate_limit_hits} hits` : ""}`}</td>
                      <td className="px-2 py-2.5"><span className={cn("inline-flex items-center gap-1", perm?.tone)}>{p.permission.satisfied ? <ShieldCheck size={13} /> : <ShieldAlert size={13} />}{perm?.label ?? p.permission.basis}</span>
                        {p.permission.reference && <div className="mt-1 max-w-[240px] text-subtle" title={p.permission.reference}>{p.permission.reference}</div>}</td>
                      <td className="px-2 py-2.5">
                        <button onClick={() => setPick(p)} disabled={!p.enabled && !p.can_enable}
                          title={!p.can_enable && !p.enabled ? "Permission must be documented before this provider can be enabled" : undefined}
                          className={cn("rounded-md border px-2 py-1 text-[11px] disabled:cursor-not-allowed disabled:opacity-40", p.enabled && p.can_enable ? "border-up/40 text-up" : "border-line text-muted")}>
                          {p.enabled && p.can_enable ? "Enabled · disable" : p.can_enable ? "Disabled · enable" : "Not permitted"}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
        {Object.keys(d.stream.primary).length > 0 && (
          <Card className="mt-4" title="Live crypto: primary exchange per instrument">
            <p className="text-xs text-muted">Each canonical pair is served by one exchange at a time (Coinbase first, Kraken if Coinbase is unhealthy). Every price names its exchange; exchanges are never blended.</p>
            <div className="mt-2 flex flex-wrap gap-2 text-xs">{Object.entries(d.stream.primary).map(([k, v]) => <span key={k} className="rounded-full border border-line px-2 py-0.5">{k} → {v ?? "none"}</span>)}</div>
          </Card>
        )}
      </>)}
      <ReasonDialog open={!!pick} title={`${pick?.enabled ? "Disable" : "Enable"} ${pick?.label ?? ""} for public display?`} danger={!!pick?.enabled}
        confirmLabel={pick?.enabled ? "Disable" : "Enable"} onClose={() => setPick(null)}
        description={pick?.enabled ? "Public visitors will stop receiving prices from this provider immediately." : "Only providers whose permission is documented can be enabled."}
        onConfirm={async (reason) => { if (pick) { await api.admin.setMarketProvider(pick.name, !pick.enabled, reason); reload(); } }} />
    </>
  );
}
