# Release Documentation

This document describes the current release status of ProspectLens, prerequisites for deployment, and operational considerations.

---

## Current Release Status

**Status: Unreleased (Alpha)**

The current codebase represents an unreleased alpha version. All features are functional and tested, but the project has not been packaged or tagged for production deployment. The baseline commit is `12af331` ("feat: complete ProspectLens product polish and motion system").

**What works:**
- Full authentication flow (Clerk session JWT verification)
- Multi-tenant lead ownership with database-enforced isolation
- Business discovery via OpenStreetMap (Nominatim + Overpass)
- Interactive intelligence map (Leaflet + OpenStreetMap tiles)
- Website auditing with SSRF protection
- Opportunity scoring and intelligence insights
- Cinematic hero with motion system
- Automated test suite (141 backend tests passing)

---

## Prerequisites for Deployment

### 1. Clerk Authentication Setup

Create separate **Development** and **Production** Clerk applications:

| Environment | Clerk Instance | Keys Required |
|-------------|----------------|---------------|
| Development | `your-dev-instance.clerk.accounts.dev` | Publishable Key, Secret Key, JWT Key, Issuer |
| Production | `your-prod-instance.clerk.accounts.dev` | Publishable Key, Secret Key, JWT Key, Issuer |

**Backend (.env):**
```
CLERK_JWT_KEY="-----BEGIN PUBLIC KEY-----\n..."  # JWKS Public Key (PEM) from Clerk Dashboard → API Keys
CLERK_ISSUER=https://your-instance.clerk.accounts.dev
CLERK_AUTHORIZED_PARTIES=https://your-frontend-domain.com,http://localhost:3000
```

**Frontend (.env.local):**
```
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_live_...   # Production publishable key
CLERK_SECRET_KEY=sk_live_...                    # Server-only, for proxy middleware
NEXT_PUBLIC_CLERK_SIGN_IN_URL=/sign-in
NEXT_PUBLIC_CLERK_SIGN_UP_URL=/sign-up
```

### 2. Database

**Development (SQLite):**
```
DATABASE_URL=sqlite:///./prospectlens.db
```

**Production (PostgreSQL 16+):**
```
DATABASE_URL=postgresql://user:password@host:5432/prospectlens
```
- Use a managed provider (Neon, Supabase, Railway, AWS RDS, etc.)
- Enable connection pooling (PgBouncer) for production workloads
- Run migrations: `ALEMBIC_DATABASE_URL=<prod_url> alembic upgrade head`

### 3. CORS Configuration

```
CORS_ORIGINS=https://your-frontend-domain.com
```

### 3. External Services

| Service | Purpose | Configuration |
|---------|---------|---------------|
| Overpass API | OSM business search | `OVERPASS_URL=https://api.overpass.ch/v1/interpreter` (optional `OVERPASS_API_KEY`) |
| Nominatim | Geocoding | `NOMINATIM_URL=https://nominatim.openstreetmap.org/search` |
| Tile Provider (Map) | Map tiles | Default: CartoDB Dark Matter. Update tile URL in `MapComponent.tsx` if changing provider. |

### 4. Frontend Build Variables

```
NEXT_PUBLIC_API_BASE_URL=https://your-api-domain.com  # Build-time, requires rebuild to change
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_live_...
NEXT_PUBLIC_CLERK_SIGN_IN_URL=/sign-in
NEXT_PUBLIC_CLERK_SIGN_UP_URL=/sign-up
```

---

## Verification Steps

Before considering a release candidate:

### Automated Checks
```bash
# Backend
cd apps/api
.venv/bin/python -m pytest -v          # 141 tests should pass
.venv/bin/alembic check                # No pending migrations

# Frontend
cd apps/web
npm run lint                            # 0 issues
npm run build                           # Successful production build
```

### Manual Checks
1. **Health endpoints**: `GET /health` → 200, `GET /` → 200
2. **Auth flow**: Sign in → `/leads` accessible, sign out → 401 on protected routes
3. **Map loads**: `/map` shows dark tiles, markers render, clustering works
4. **Discovery**: Search returns OSM businesses with coordinates
5. **Lead CRUD**: Create, list, update, delete leads (own only)
6. **Audit**: Trigger audit → scoring runs automatically
7. **Intelligence**: `/intelligence` shows per-user metrics
8. **Mobile**: Map/list toggle works, responsive layout

---

## Environment Configuration Reference

### Backend (apps/api/.env)
```
PROJECT_NAME=ProspectLens
ENVIRONMENT=production
DATABASE_URL=postgresql://user:pass@host:5432/prospectlens
OVERPASS_URL=https://api.overpass.ch/v1/interpreter
OVERPASS_API_KEY=your_key_here
NOMINATIM_URL=https://nominatim.openstreetmap.org/search
OVERPASS_TIMEOUT=25
HTTP_TIMEOUT=30.0
CACHE_TTL_SECONDS=3600
SLOW_RESPONSE_THRESHOLD_MS=2000.0
CORS_ORIGINS=https://your-frontend.com
CLERK_JWT_KEY="-----BEGIN PUBLIC KEY-----\n..."
CLERK_ISSUER=https://your-prod.clerk.accounts.dev
CLERK_AUTHORIZED_PARTIES=https://your-frontend.com
```

### Frontend (apps/web/.env.local)
```
NEXT_PUBLIC_API_BASE_URL=https://your-api.com
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=pk_live_...
NEXT_PUBLIC_CLERK_SIGN_IN_URL=/sign-in
NEXT_PUBLIC_CLERK_SIGN_UP_URL=/sign-up
CLERK_SECRET_KEY=sk_live_...
```

---

## Database Migration & Backup Precautions

### Migration Strategy
```bash
# Fresh database (CI, new environments)
ALEMBIC_DATABASE_URL=<url> alembic upgrade head

# Existing database (legacy schema)
alembic stamp 1723619783a0   # Record baseline without running it
alembic upgrade head         # Apply ownership migration
```

### Backup Before Migration
```bash
# SQLite
cp prospectlens.db prospectlens.db.backup.$(date +%F)

# PostgreSQL
pg_dump -Fc -h host -U user prospectlens > prospectlens_$(date +%F).dump
```

### Post-Migration Verification
```bash
alembic current                    # Should show 590ec303d797
alembic history --verbose          # Verify revision chain
# Check data integrity:
sqlite3 prospectlens.db "PRAGMA foreign_key_check;"
```

### Founder Migration (One-time)
```bash
# Dry run first
python scripts/assign_founder.py --user-id user_xxx --database-url sqlite:///./prospectlens.db

# Apply with backup
python scripts/assign_founder.py --user-id user_xxx --execute --backup /path/backup.db
```

---

## Rollback Considerations

### Code Rollback
```bash
git revert <commit-hash>           # For specific commits
git reset --hard <tag>             # For tagged releases (if tagged)
```

### Database Rollback
```bash
# Alembic downgrade (tested in CI)
alembic downgrade 1723619783a0     # Reverts ownership migration

# From backup (SQLite)
cp prospectlens.db.backup prospectlens.db

# From backup (PostgreSQL)
pg_restore -h host -U user -d prospectlens prospectlens_2026-12-13.dump
```

### Configuration Rollback
- Revert `.env` files to previous values
- Restart services after config changes
- Verify Clerk keys match the instance

---

## Known Limitations (Free Hosting)

| Component | Limitation | Impact |
|-----------|------------|--------|
| **Render Free** | Spins down after 15 min inactivity | Cold starts 10-30s on first request |
| **Neon Free** | Scales to zero, 0.5 GB storage | First query latency; monitor storage |
| **Clerk Hobby** | 10k MAU free | Upgrade required beyond 10k monthly active users |
| **CartoDB Tiles** | Generous but not unlimited free | Monitor usage; plan for Stadia/Thunderforest if needed |
| **Overpass/Nominatim** | Public rate limits (1 req/s Nominatim) | Built-in caching (1hr TTL) mitigates; not guaranteed SLA |
| **Background workers** | Not available on free tiers | Async tasks (audit→score) run inline; may block request |

**Do not claim production readiness or guaranteed uptime.** This is an alpha open-source project.

---

## Release Checklist

- [ ] All automated tests pass (backend + frontend)
- [ ] Production Clerk instances configured (separate dev/prod)
- [ ] PostgreSQL provisioned with connection pooling
- [ ] CORS_ORIGINS set to production frontend domain
- [ ] Clerk authorized parties include production frontend
- [ ] Database migrations applied and verified
- [ ] Backup strategy documented and tested
- [ ] SETUP.md and README.md reviewed for accuracy
- [ ] No real secrets in documentation or code
- [ ] CHANGELOG.md updated with unreleased changes
- [ ] Tag created: `v0.1.0-alpha` (or appropriate version)
- [ ] Release notes drafted from CHANGELOG.md

---

## Post-Release Monitoring

- Clerk dashboard: authentication success/failure rates
- Database: connection count, query latency, storage
- Map tiles: provider quota usage
- Overpass/Nominatim: request rates, error rates
- Application logs: 401/503 rates, audit/scoring failures
- Frontend: build times, bundle size, Core Web Vitals

---

**This document reflects the state of the unreleased codebase as of commit `12af331` plus subsequent uncommitted work. Do not treat this as a production release.**