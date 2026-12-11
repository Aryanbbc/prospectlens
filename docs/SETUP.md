# ProspectLens — Local Development & Production Setup

ProspectLens = FastAPI backend (`apps/api`) + Next.js frontend (`apps/web`).
Business discovery data comes from OpenStreetMap (Nominatim + Overpass);
the basemap is Google Maps. Scoring/auditing run server-side.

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
| `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY` | Yes for the map | Browser Google Maps key (see §3). Without it, `/map` shows setup guidance; search/list still work. |
| `NEXT_PUBLIC_GOOGLE_MAP_ID` | No (default `DEMO_MAP_ID`) | Cloud-based Map ID for styling Advanced Markers (e.g. dark basemap). |

> All `NEXT_PUBLIC_*` values are embedded in the client bundle by design.
> Treat the Maps key as a *public, referrer-restricted* browser key — never
> put server secrets in frontend variables. Real keys must never be committed.

## 3. Google Maps configuration

1. In Google Cloud Console, enable **Maps JavaScript API** and billing.
2. Create a **Browser (HTTP referrer) key** with:
   - API restrictions: **Maps JavaScript API only**
   - Application restrictions: **Websites**, referrers = your origins,
     e.g. `http://localhost:3000/*` and `https://<production-domain>/*`
3. Put the key in `apps/web/.env.local` as `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY`.
4. (Optional) Create a Cloud-based **Map ID** and set
   `NEXT_PUBLIC_GOOGLE_MAP_ID` to style Advanced Markers; without one the
   app uses `DEMO_MAP_ID` (markers still render, basemap styling is Google's default).
5. Restart/rebuild the frontend after changing any of these values.

Failure modes are visible in the UI: missing key → setup overlay on `/map`;
invalid/disabled key → authorization error banner (search and lists keep working).

## 4. Production notes

- Build the frontend with the production `NEXT_PUBLIC_API_BASE_URL`, then
  `npm run build && npm run start` (or deploy `.next` via your platform).
- Set backend `CORS_ORIGINS` to the exact production frontend origin(s).
- Fonts are self-hosted by `next/font` at build time (no runtime Google Fonts
  requests); the Three.js hero chunk loads lazily after first paint and only
  on capable devices — the static topographic poster is the fallback.
- Settings-page preferences (motion, discovery defaults) are stored in
  `localStorage` only; there are no per-user accounts.

## 5. Known limitations

- SQLite is the dev database; production should use a managed Postgres
  (`DATABASE_URL`) — schema/migrations via Alembic are included in the stack.
- Discovery depends on public Overpass/Nominatim availability and rate limits.
- The map's basemap styling is Google-default unless a cloud Map ID is configured.
- `/api/v1/meta` flags: `lead_scoring` enabled; `ai_analysis` is not implemented.
