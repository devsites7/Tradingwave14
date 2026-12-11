# TradingWave — Web (Next.js 15)

Frontend for TradingWave ("Trade Smarter. Automate Better."). App Router, React 19, TypeScript, Tailwind 3, framer-motion, dnd-kit, recharts, lightweight-charts.

## Scripts
| Script | What it does |
|---|---|
| `npm run dev` | Dev server on :3000 |
| `npm run build` | Production build (`output: standalone`, used by the Dockerfile) |
| `npm run build:pages` | Static export for GitHub Pages → `out/` with basePath `/<repo name>` (default `/tradingwave13`), trailing slashes, `.nojekyll` |
| `npm run lint` | ESLint (next/core-web-vitals + next/typescript) |
| `npm run typecheck` | `tsc --noEmit` |

## Config
`NEXT_PUBLIC_API_URL` (default `http://localhost:8000/api/v1`) — baked in at build time. See `.env.example`.
The GitHub Pages build talks to whatever API URL was set at build time; with no reachable API every app page shows an "API unavailable" banner (no fake data — only the landing hero visual is illustrative).

## Routes (all export-safe, client-side data fetching, query strings instead of dynamic segments)
- Public portal: `/`, `/markets`, `/stocks`, `/derivatives`, `/commodities`, `/global-markets`, `/crypto`, `/forex`, `/news`, `/calendar`, `/learn`, `/learn/[slug]`, `/about`, `/contact`, `/careers`, `/blog`, `/developers`, `/faq`, `/legal/[doc]`
- Product: `/platform`, `/platform/[slug]` (strategy-builder, ai-strategy, backtesting, paper-trading, brokers, risk-management), `/pricing`
- Auth: `/login` (with MFA step), `/signup`
- App: `/app`, `/app/strategies`, `/app/strategies/edit?id=`, `/app/backtest?strategy=&id=`, `/app/paper`, `/app/brokers`, `/app/terminal`, `/app/waveai`, `/app/settings`
- Admin: `/admin`, `/admin/users`, `/admin/audit`

## Structure
- `lib/market.ts` — market-data client: per-instrument quote store (`useQuote`, so a tick re-renders only its row), one shared WebSocket per tab with REST fallback and reconnect backoff, connection state (connecting / waking / offline).
- `components/market/*` — ticker, Markets in Motion chart (`PriceChart.tsx`, Lightweight Charts™ by TradingView, attribution logo kept), overview, movers, news, economic calendar, sessions, status badges.
- `components/home/*` — kinetic hero (split-text reveals, rotating words, illustrative candlestick canvas), portal sections. All motion respects `prefers-reduced-motion`.
- `lib/analytics.ts` + `components/site/Consent.tsx` — consent-gated analytics hook; nothing loads without `NEXT_PUBLIC_ANALYTICS_*` and consent.
- `lib/api.ts` — typed client for the shared API contract; JWT kept in memory + localStorage; 401 → sign-out event; network failure → API-down banner.
- `lib/auth.tsx`, `lib/theme.tsx` — auth guard/session and dark/light theme (CSS-variable tokens in `app/globals.css`).
- `components/builder/*` — Visual (dnd-kit), AI and Code (JSON + live validation) strategy builder tabs; all produce Strategy DSL v1.

## Docker
`docker build --build-arg NEXT_PUBLIC_API_URL=https://api.example.com/api/v1 -t tradingwave-web . && docker run -p 3000:3000 tradingwave-web`
