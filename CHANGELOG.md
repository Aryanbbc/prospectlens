# Changelog

All notable changes to ProspectLens will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added — Authentication & Multi-Tenancy
- **Clerk session-token authentication** for FastAPI backend using official Python SDK (`clerk_backend_api`)
  - Networkless RS256 JWT verification via instance PEM public key (`CLERK_JWT_KEY`)
  - Authorized-party (`azp`) allowlist validation (`CLERK_AUTHORIZED_PARTIES`)
  - Issuer (`iss`) enforcement against `CLERK_ISSUER`
  - Session-token only acceptance (`accepts_token=["session_token"]`)
  - Fail-closed 401/503 responses
- **Frontend Clerk integration** (Next.js 16 / `@clerk/nextjs` v7)
  - `ClerkProvider` in root layout with conditional rendering
  - `ClerkAuthBridge` component bridging `getToken()` to API client
  - Next.js 16 proxy middleware (`src/proxy.ts`) protecting `/leads`, `/intelligence`, `/map`, `/settings`
  - Per-user discovery preferences stored in `localStorage` (namespaced by Clerk `sub`)
- **Database ownership model** (Alembic migration `590ec303d797`)
  - `leads.user_id` column (Clerk `sub`, nullable for legacy rows)
  - Composite unique constraint `uq_leads_user_business` (`user_id`, `business_id`)
  - Shared `businesses` catalog (deduplicated by `source + osm_id`)
  - Named foreign keys with explicit cascade/delete behavior:
    - `website_audits.lead_id` → CASCADE
    - `detected_opportunities.lead_id` → CASCADE
    - `detected_opportunities.audit_id` → CASCADE
    - `lead_score_snapshots.lead_id` → CASCADE
    - `lead_score_snapshots.audit_id` → SET NULL
  - Founder migration tooling (`scripts/assign_founder.py`) with dry-run, backup, conflict detection

### Added — Intelligence Map Migration (Google Maps → Leaflet + OpenStreetMap)
- **Leaflet 1.9 + React Leaflet 4.2** map implementation
  - Client-only dynamic import (`ssr: false`) for Next.js 16 compatibility
  - Custom markers with color-coded website status (white=selected, bone=listed, amber=no website, grey=unknown)
  - Marker clustering with custom radial-gradient cluster icons (matching original Google Maps design)
  - Fit-bounds on discovery results, center-on-selection, smooth pan with reduced-motion support
- **OpenStreetMap-compatible tiles**
  - Default provider: CartoDB Dark Matter (`https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png`)
  - Required attribution: `© OpenStreetMap contributors (ODbL) · Map © CARTO`
  - Configurable tile URL for alternative providers (Stadia Maps, Thunderforest)
  - **Note**: Default tile provider has generous free limits but is not guaranteed unlimited
- **Removed Google Maps dependencies**
  - `@googlemaps/js-api-loader`, `@googlemaps/markerclusterer`, `@types/google.maps`
  - No Google Maps API key required
  - External links now point to OpenStreetMap.org

### Added — Security Hardening
- **SSRF-protected website auditor** (`apps/api/app/providers/website/http.py`)
  - DNS A/AAAA resolution with IP validation
  - Blocks private, loopback, link-local, multicast, unspecified IP ranges
  - IP pinning + Host header preservation + SNI verification
  - No redirect following, 1 MB response limit, TLS verification
  - Transport tracing instrumentation for verification tests
- **Transport verification tests** (`test_transport_verification.py`)
  - IPv4/IPv6 pinning, TLS SNI, DNS rebinding prevention, redirect blocking, proxy isolation

### Added — UI/UX Improvements
- **Motion system** with OS-level and app-level reduced-motion support
  - CSS-first entrance animations (`.pl-rise`, `.pl-fade-up`)
  - `prefers-reduced-motion` media query + app-level `data-motion` attribute
  - IntersectionObserver-based hero canvas pause when off-screen
- **Design system refinements** (Phase 9)
  - "Black topographic universe" theme: void/abyss/panel surfaces, hairline borders, bone/fog/mist typography
  - Semantic color tokens (signal, bone, fog, mist) with CSS variables
  - Corner-tick survey markers (`.pl-corners`), chips, buttons, inputs
- **Cinematic hero** with Three.js terrain scene (lazy-loaded, capability-gated)
  - Procedural ridge-field terrain, particle dust, peak signals
  - Capability detection (WebGL2, deviceMemory, connection.saveData, screen size)
  - Static SVG topographic poster fallback

### Changed — Backend
- **FastAPI application** (`apps/api/app/main.py`)
  - Lifespan handler for signal definition seeding
  - CORS middleware with configurable origins
  - Health (`/health`), root (`/`), meta (`/api/v1/meta`) public endpoints
- **Configuration** (`apps/api/app/core/config.py`)
  - Pydantic Settings v2 with `.env` loading
  - All Clerk, OSM, and timeout settings environment-driven
- **Database layer** (`apps/api/app/core/database.py`)
  - SQLAlchemy 2.1 engine with SQLite FK enforcement (`PRAGMA foreign_keys=ON`)
  - Conditional connect args for SQLite vs PostgreSQL
- **Lead service** (`apps/api/app/services/leads.py`)
  - Owner-scoped CRUD with composite uniqueness enforcement
  - Shared business catalog with per-user lead deduplication
  - Score-sorted listing via correlated subquery (latest snapshot per lead)
- **Website audit service** (`apps/api/app/services/website_audit.py`)
  - Owner-scoped audit triggering and history
  - Automatic opportunity detection and scoring post-audit (non-blocking)
- **Intelligence/Insights service** (`apps/api/app/services/insights.py`)
  - Per-user aggregated insights (summary, high-priority leads, critical findings, category breakdown)
- **Scoring service** (`apps/api/app/services/scoring.py`)
  - Signal-based scoring with severity weights, freshness decay, confidence thresholds
  - Snapshot persistence with versioned algorithm and config snapshots

### Changed — Frontend
- **Next.js 16** with Turbopack, React 19, Tailwind 4
- **API client** (`apps/web/src/services/api.ts`)
  - `AuthRequiredError` for unauthenticated calls
  - Token getter bridge via `ClerkAuthBridge`
  - Typed endpoints for all backend routes
- **Map page** (`apps/web/src/app/map/page.tsx`)
  - Simplified to dynamic import of `MapComponent` (client-only)
  - Search form, results sidebar, mobile map/list toggle
- **Intelligence page** (`apps/web/src/app/intelligence/page.tsx`)
  - Per-user insights dashboard with metrics, critical findings, high-priority leads, stale audits
- **Leads page** (`apps/web/src/app/leads/page.tsx`)
  - Pipeline status filters, search, score sorting, inline edit/delete/audit modals
- **Authentication pages** (`apps/web/src/app/sign-in/`, `apps/web/src/app/sign-up/`)
  - Clerk-hosted components with custom appearance

### Fixed
- **Alembic migrations** now support both SQLite (table rebuild) and PostgreSQL (ALTER) paths
- **Website auditor** transport verification prevents DNS rebinding, SSRF, redirect attacks
- **Clerk authentication** fails closed (503) when misconfigured, never exposes config details
- **Marker clustering** uses deterministic keys for React reconciliation

---

## [0.1.0-alpha] - 2026-12-13
Baseline commit `12af331` — "feat: complete ProspectLens product polish and motion system"

### Added (Pre-10.5)
- Core business discovery via OpenStreetMap (Nominatim + Overpass)
- Lead management with pipeline stages
- Website auditing with SEO/technical metrics
- Scoring engine with signal-based opportunity detection
- Intelligence dashboard with per-lead insights
- Cinematic hero with Three.js terrain
- Design system (Phase 9)

---

*This changelog covers changes since the baseline commit `12af331`. The current state is unreleased.*