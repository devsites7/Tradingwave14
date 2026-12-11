export const inr = (n: number | null | undefined, digits = 0) =>
  n === null || n === undefined || Number.isNaN(n)
    ? "—"
    : new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: digits, minimumFractionDigits: digits }).format(n);

export const usd = (n: number | null | undefined, digits = 2) =>
  n === null || n === undefined || Number.isNaN(n)
    ? "—"
    : new Intl.NumberFormat("en-US", { style: "currency", currency: "USD", maximumFractionDigits: digits, minimumFractionDigits: digits }).format(n);

/** Currency-aware money: USD for crypto runs, INR otherwise. */
export const money = (n: number | null | undefined, currency: string | null | undefined, digits?: number) =>
  currency === "USD" ? usd(n, digits ?? 2) : inr(n, digits ?? 0);

export const num = (n: number | null | undefined, digits = 2) =>
  n === null || n === undefined || Number.isNaN(n) ? "—" : new Intl.NumberFormat("en-IN", { maximumFractionDigits: digits, minimumFractionDigits: digits }).format(n);

/** Accepts either a fraction (0.12) or a percent (12) heuristically: values with |x|<=1.5 treated as fractions. */
export const pct = (n: number | null | undefined, digits = 2, assumeFraction = true) => {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  const v = assumeFraction && Math.abs(n) <= 1.5 ? n * 100 : n;
  return `${v.toFixed(digits)}%`;
};

export const dt = (s: string | number | null | undefined) => {
  if (s === null || s === undefined || s === "") return "—";
  const d = typeof s === "number" ? new Date(s < 1e12 ? s * 1000 : s) : new Date(s);
  if (Number.isNaN(d.getTime())) return String(s);
  return d.toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
};

export const d = (s: string | number | null | undefined) => {
  if (s === null || s === undefined || s === "") return "—";
  const x = typeof s === "number" ? new Date(s < 1e12 ? s * 1000 : s) : new Date(s);
  return Number.isNaN(x.getTime()) ? String(s) : x.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "2-digit" });
};

export const cn = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");
export const signClass = (n: number | null | undefined) => (n === null || n === undefined ? "" : n > 0 ? "text-up" : n < 0 ? "text-down" : "");
