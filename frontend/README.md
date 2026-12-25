# Twiggy Genie — Frontend

React 19 + Vite + TypeScript + Tailwind CSS v4 + Zustand interface for **Twiggy Genie**.

## Structure

- `src/types/api.ts` — Shared TypeScript interfaces matching FastAPI schemas
- `src/lib/api.ts` — REST client with `VITE_API_BASE_URL` support and safe non-JSON error handling
- `src/store/useGenieStore.ts` — Zustand store (profile, chat, server-sourced cart, preview, tracking, traces)
- `src/components/`:
  - `ProfileBar.tsx` — Create/switch evaluation profiles (`diet`, `city`, `budget`, `allergens`)
  - `ChatPanel.tsx` — Multi-turn chat with quick suggestions and dish cards
  - `CartPanel.tsx` — Live server-backed cart with quantity controls and removal
  - `OrderPreviewCard.tsx` — Itemised order preview, ETA, warnings, explicit Confirm/Reject, and `> ₹2,000` extra confirmation checkbox
  - `TrackingPanel.tsx` — Order timeline (`PLACED → DELIVERED`), refresh, simulator advance, and cancel
  - `DebugTracePanel.tsx` — Collapsible developer trace showing agent stage, MCP tool calls, latency, and errors (secrets redacted)

## Development

```powershell
npm install
npm run dev
```

In development, [vite.config.ts](vite.config.ts) proxies `/api` and `/health` from `http://localhost:5173` to FastAPI at `http://127.0.0.1:8000`.

## Type-Check & Build

```powershell
npx tsc --noEmit
npm run build
```

For production deployment (Vercel / Cloudflare Pages / Netlify), set `VITE_API_BASE_URL` to your backend URL (no trailing slash). See [../docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md).
