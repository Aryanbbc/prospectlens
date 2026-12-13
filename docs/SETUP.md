# ProspectLens — Local Development & Production Setup

ProspectLens = FastAPI backend (`apps/api`) + Next.js frontend (`apps/web`).
Business discovery data comes from OpenStreetMap (Nominatim + Overpass);
the intelligence map uses Leaflet with OpenStreetMap-compatible tiles.
Scoring/auditing run server-side.

## 1. Backend (FastAPI, Python 3.12)

```bash
cd apps/api
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env        # adjust as needed (see table below)
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Health check: `curl http://localhost:8000/health` → `{"status":"healthy",...}`.
API docs: `http://localhost:8000/docs`. Tests: `.venv/bin/python -m pytest -q`
(uses isolated test databases; never touches the dev database).

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./prospectlens.db` | SQLite file (relative to `apps/api`). Swap for Postgres in production. |
| `CORS_ORIGINS` | `http://localhost:3000` | **Comma-separated frontend origins** allowed by CORS. In production set this to your deployed frontend URL(s), e.g. `https://app.example.com`. |
| `OVERPASS_URL` / `NOMINATIM_URL` | public OSM endpoints | Discovery providers. |
| `OVERPASS_TIMEOUT`, `HTTP_TIMEOUT`, `CACHE_TTL_SECONDS` | `25`, `30.0`, `3600` | Provider timeouts/cache. |
| `SLOW_RESPONSE_THRESHOLD_MS` | `2000.0` | Audit signal threshold used by scoring explanations. |
| `CLERK_JWT_KEY` | *(required)* | PEM public signing key from Clerk Dashboard → API keys page. |
| `CLERK_ISSUER` | *(required)* | Instance Frontend API URL, e.g. `https://<instance>.clerk.accounts.dev`. |
| `CLERK_AUTHORIZED_PARTIES` | `http://localhost:3000` | Comma-separated frontend origins for the `azp` claim. |

## 2. Frontend (Next.js)

```bash
cd apps/web
npm install
cp .env.example .env.local  # fill in your own values; never commit .env.local
npm run dev                 # http://localhost:3000
# production:
npm run build && npm run start
```

| Variable | Required | Purpose |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | No (default `http://localhost:8000`) | Backend base URL. **Build-time** variable — changing it requires a rebuild. |
| `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` | **Yes** | Clerk (publishable) key from the Clerk Dashboard. Without it the app fail-closes to a configuration-error screen — no anonymous access. |
| `NEXT_PUBLIC_CLERK_SIGN_IN_URL` / `…_SIGN_UP_URL` | No | Auth page paths (defaults `/sign-in`, `/sign-up`). |
| `CLERK_SECRET_KEY` | **Yes** | Clerk secret key for Next.js proxy middleware (server-only, never `NEXT_PUBLIC_*`). |

> All `NEXT_PUBLIC_*` values are embedded in the client bundle by design.
> Treat keys as public by design — never put server secrets in frontend variables.
> Real keys must never be committed.

### Intelligence Map (Leaflet) Configuration

The map uses Leaflet with OpenStreetMap-compatible tiles. No Google Maps API key is required.

**Default tile provider**: CartoDB Dark Matter
```
https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png
```

**Required attribution** (automatically displayed):
```
© OpenStreetMap contributors (ODbL) · Map © CARTO
```

**Important**: CartoDB's free tier has generous limits but is not guaranteed to offer unlimited free usage. Review their [usage policy](https://carto.com/attributions/) before production deployment. Alternative providers include Stadia Maps (OSM) and Thunderforest — update the tile URL in `apps/web/src/app/map/MapComponent.tsx` if switching providers.

## 3. Production notes

- Build the frontend with the production `NEXT_PUBLIC_API_BASE_URL`, then
  `npm run build && npm run start` (or deploy `.next` via your platform).
- Set backend `CORS_ORIGINS` to the exact production frontend origin(s).
- Fonts are self-hosted by `next/font` at build time (no runtime Google Fonts
  requests); the Three.js hero chunk loads lazily after first paint and only
  on capable devices — the static topographic poster is the fallback.
- Settings-page preferences (motion, discovery defaults) are stored in
  `localStorage` only; there are no per-user accounts.

## 4. Authentication (backend verification)

Protected endpoints (`/api/v1/discovery/search`, all `/api/v1/leads…`,
`/api/v1/leads/{id}/website-audits`, `/api/v1/website-audits/{id}`,
`/api/v1/intelligence/insights`) require a Clerk **session token**:
`Authorization: Bearer <jwt>`. `/health`, `/`, and `/api/v1/meta` stay public.

How it works:

- The backend verifies tokens with Clerk's official Python SDK
  (`clerk_backend_api.authenticate_request`) using the instance **PEM public
  signing key** (`CLERK_JWT_KEY`) — verification is local RS256 signature
  checking, no network call and **no Clerk secret key needed on the backend**.
- The SDK validates signature, `exp`/`nbf`, and the authorized-party (`azp`)
  allowlist (`CLERK_AUTHORIZED_PARTIES`); the backend additionally checks
  `iss` against `CLERK_ISSUER` on the verified payload, then trusts `sub`
  as the user identity. Only session tokens are accepted
  (`accepts_token=["session_token"]`) — API keys/machine tokens are rejected.
- Missing/invalid/expired tokens → `401` with `WWW-Authenticate: Bearer`;
  missing/unusable Clerk configuration → fail-closed `503`.
- Where to get values: Clerk Dashboard → **API keys** page. The public key is
  the *JWKS Public Key* (PEM). `CLERK_ISSUER` is your instance's Frontend API
  URL (`https://<instance>.clerk.accounts.dev`). Development and production
  are separate Clerk instances with separate keys and user IDs — configure
  each environment separately, and set authorized parties to that
  environment's frontend origin(s) (`http://localhost:3000` locally, your
  production domain in production).

> ✅ **Ownership state (Phase 10.4.2.3+):** every lead-scoped query is filtered
> by the verified `sub` (`leads.user_id`); businesses and signal definitions
> remain shared catalog/reference data. Legacy rows with `user_id = NULL` are
> preserved but inaccessible until the founder-assignment migration.

### Frontend integration

- `src/proxy.ts` (Next.js 16 proxy convention) protects `/leads`,
  `/intelligence`, `/map`, and `/settings` via Clerk middleware; `/` (hero),
  `/sign-in`, and `/sign-up` stay public. Discovery search requires a
  session — signed-out visitors are sent to sign-in.
- `ClerkProvider` is mounted in the root layout only when
  `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` is set; without it the app renders a
  configuration-error screen (fail closed — no anonymous data access).
- A bridge component registers Clerk's `getToken()` into the API client
  (`src/services/api.ts`); every protected call sends
  `Authorization: Bearer <session JWT>` (Clerk refreshes the ~60s tokens
  transparently). The backend `sub` is the only trusted identity — the
  frontend never sends a user ID.
- Discovery-default preferences are stored per Clerk user
  (`localStorage` key namespaced by user ID); the motion preference stays
  device-level by design.
- Setup: create the app in the Clerk Dashboard (separate Development and
  Production instances), copy each instance's publishable key into the
  matching frontend environment, and set the backend's `CLERK_*` variables
  for the same instance pair.

## 5. Database migrations (Alembic)

Schema changes are managed by Alembic (`apps/api/alembic.ini`,
`apps/api/migrations/`). `create_all()` runs only outside production
(`ENVIRONMENT=production` disables it) — migrations are authoritative.

```bash
cd apps/api
# Fresh database:
ALEMBIC_DATABASE_URL=sqlite:///./prospectlens.db .venv/bin/alembic upgrade head
# Existing database created before Alembic (verify schema first, then):
.venv/bin/alembic stamp 1723619783a0   # record baseline, do not re-run it
.venv/bin/alembic upgrade head
```

Revisions: `1723619783a0` (baseline schema) → `590ec303d797` (lead
ownership: `leads.user_id`, composite uniqueness, FK cascades). Existing
leads keep `user_id = NULL` until the founder-assignment migration; they
are preserved but invisible to owner-scoped endpoints until assigned.

## 6. Known limitations

- SQLite is the dev database; production should use a managed Postgres
  (`DATABASE_URL`) — schema/migrations via Alembic are included in the stack.
- Discovery depends on public Overpass/Nominatim availability and rate limits.
- The map uses OpenStreetMap-compatible tiles (CartoDB Dark Matter by default).
  The default tile provider has generous free limits but is not guaranteed to offer unlimited free usage.
- `/api/v1/meta` flags: `lead_scoring` enabled; `ai_analysis` is not implemented.