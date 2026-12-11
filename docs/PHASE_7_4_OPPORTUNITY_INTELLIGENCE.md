# Phase 7.4 — Opportunity Intelligence & Prioritization: Milestone 1 (Scoring Explainability)

## Endpoint

`GET /api/v1/leads/{lead_id}/score` — read-only retrieval of a lead's latest
`LeadScoreSnapshot` explainability breakdown.

### Response (`LeadScoreResponse`)
`lead_id`, `score`, `status`, `algorithm_version`, `snapshot_id`,
`source_audit_id`, `created_at`, `signals_considered`, `signals_excluded`,
`category_totals`, `calculation`.

Each `signals_considered[]` entry carries the persisted scoring evidence
(`signal_id`, `severity`, `confidence`, `base_points`, `freshness_factor`,
`confidence_factor`, `contribution`, `eligible`) plus human-readable metadata:
`title`, `explanation`, and `metadata_source`.

### `metadata_source` semantics
- **`snapshot`** — `title`/`explanation` were captured inside the persisted
  snapshot breakdown at scoring time. Values may be `null` if no signal
  definition existed when the score was calculated; the entry still
  originated from the snapshot.
- **`unavailable`** — legacy snapshot created before metadata capture; the
  fields were never persisted. The API returns explicit `null` values and
  does **not** enrich them from the current `SignalDefinition` table.

## Historical metadata stability
Signal titles/explanations are embedded into `signals_considered` when
`ScoringService.calculate_score()` runs (from the `SignalDefinition` in
effect at that moment). Later edits to `SignalDefinition` therefore cannot
change the explanation attached to an existing snapshot. Captured
metadata travels with the snapshot regardless of subsequent definition edits.

## Read-only behavior
The endpoint only reads: it verifies the lead exists, loads the latest
snapshot (`ScoringService.get_latest_snapshot`), and returns its persisted
breakdown. It never calls `score_lead()`, `calculate_score()`,
`persist_snapshot()`, or signal detection; never creates/modifies
`LeadScoreSnapshot`, `DetectedOpportunity`, `WebsiteAudit`, or `Lead`
records; and performs no network requests. Verified by
`test_get_lead_score_read_only_guarantee` (mock assertions + record/timestamp
counts unchanged).

## Latest snapshot selection (incl. algorithm versions)
The latest snapshot is selected by `created_at DESC` for the requested lead.
Snapshots from different `algorithm_version` values coexist
(unique key `(audit_id, algorithm_version)`); selection is purely
chronological and never mixes evidence across snapshots or audits.

## Error cases
- Nonexistent lead → `404` (existing `LeadNotFoundError` convention).
- Existing lead with no snapshot → `404` (`No score snapshot found...`).
- Empty/incomplete breakdowns degrade to documented defaults:
  `signals_considered=[]`, `signals_excluded=[]`, `category_totals={}`,
  `calculation={}`; incomplete signal entries get `title/explanation=null`
  appropriately.

## Known scoring distinction (Phase 7.3, unchanged)
`raw_total` (in `calculation`) aggregates **all** signal contributions,
while `category_totals` reports the **strongest contribution per category**
only. The final score is derived from `raw_total`, capped at 100. Both
values are returned faithfully as persisted.

## Limitations
- Legacy snapshots (pre-remediation) have no historical metadata;
  `metadata_source="unavailable"` with `null` title/explanation.
- No migration/backfill of legacy snapshots is performed.
- The endpoint is read-only and never recalculates scores.

---

# Milestone 2 — Lead Prioritization & Score Sorting

## Query parameters
`GET /api/v1/leads` now accepts optional `sort_by=score` and `order=asc|desc`
(default `desc` when sorting by score). Examples:

- `GET /api/v1/leads?sort_by=score&order=desc`
- `GET /api/v1/leads?sort_by=score&order=asc`
- Combined with existing params: `?status=new&sort_by=score&order=desc&skip=0&limit=50`

Invalid `sort_by`/`order` values return FastAPI's standard `422` validation
response. There is no backend text-search parameter (search remains a
frontend-only filter, as before).

## Latest snapshot selection
Each lead's score comes from exactly one snapshot: the correlated subquery
selecting snapshot `id` for that lead ordered by `created_at DESC, id DESC`
(deterministic tie-break), outer-joined in a single list query. Historical
snapshots never duplicate a lead, algorithm versions are never combined,
and sorting happens in SQL **before** `offset`/`limit` pagination (so
pages reflect global score order, without overlap). Existing `status`
filter and pagination semantics are preserved; without `sort_by=score`
the previous default (unordered) behaviour is unchanged.

## Response fields
List items (`LeadResult`) additionally expose:
- `opportunity_score` — latest snapshot score, or `null` if unscored.
- `score_snapshot_id` — latest snapshot id, or `null`.
- `score_algorithm_version` — latest snapshot's version, or `null`.

Single-lead create/get/update responses carry these as `null` defaults
(they are populated by the list endpoint).

## Unscored leads
Leads with no snapshot (or a null score) remain visible with
`opportunity_score=null` and sort **last in both directions**
(`score IS NULL` is the primary sort key). Ties break deterministically
by lead `id ASC` in both directions.

## Read-only retrieval
Listing never invokes scoring: no `score_lead`/`calculate_score`/
`persist_snapshot` calls, no recalculation, no writes, no network calls.
The frontend displays the server-provided score verbatim and performs no
score computation.

## Database index
Added composite index `ix_lead_score_snapshots_lead_created_id`
on `(lead_id, created_at, id)` in `LeadScoreSnapshot.__table_args__`.
It accelerates the latest-snapshot subquery (equality on `lead_id`,
ordered scan by `created_at DESC, id DESC`) used by every list request.
Created by `Base.metadata.create_all` on fresh databases; this project
has no migration system, so existing databases should create the index
manually (e.g. `CREATE INDEX IF NOT EXISTS ...`) to benefit — the query
remains correct without it.

## Frontend
Saved Leads page: each card shows `Opportunity score: N / 100`
("Observed website improvement opportunities") or `Not scored`; a distinct
score-sort select (high→low / low→high / off) drives backend
`sort_by=score&order=...` and disables the name-sort select while active.
Existing loading/error/empty states, status pills, and client-side search
are preserved.

---

# Milestone 3a — Actionable Intelligence API

## Endpoint
`GET /api/v1/intelligence/insights?limit=10` (limit 1–50, default 10; invalid → 422).
Read-only aggregation over each lead's **latest audit** and **latest score
snapshot**. Never recalculates scores, runs detection, or writes anything.

## Latest-audit selection policy
Exactly one audit per lead: any status, ordered by
`created_at DESC NULLS LAST, id DESC` (explicit `created_at IS NULL` key
first, portable across SQLite/PostgreSQL). Equal timestamps → higher id
wins; all-null timestamps → higher id wins. Findings are evidence from
that recorded audit — **not** independently re-verified live defects.
(Scoring's `_pick_source_audit` behaves the same way — latest regardless
of status; its docstring was corrected to match, behaviour unchanged.)

## Response sections
- `generated_at`, `summary` — full-dataset counts, unaffected by `limit`:
  `total_leads`, `scored_leads` (leads whose latest snapshot exists),
  `critical_leads`, `critical_findings`, `stale_audit_leads`,
  `unknown_audit_age_leads`.
- `critical_findings` — `DetectedOpportunity` rows on the latest audit
  whose **current** `SignalDefinition.severity = 'critical'` (discovered by
  severity, never hardcoded signal IDs; today only `WEBSITE_UNREACHABLE`
  qualifies). Titles/explanations come from the current definition
  (`metadata_source="current_definition"`) because this is a current view,
  unlike stable M1 snapshot explanations. Ordered audit date desc (nulls
  last), lead id, signal id.
- `high_priority_leads` — "Highest Opportunity Scores": latest snapshot
  (M2 policy `created_at DESC, id DESC`), score > 0, ordered score DESC,
  lead id ASC. Includes snapshot id/version/dates plus source audit
  id/status/date when available.
- `stale_audits` — latest audit strictly older than 90 days
  (`created_at < generated_at − 90d`; exactly 90 days is **not** stale),
  oldest first, with `audit_age_days` and latest-snapshot metadata.
  Stale evidence means "re-audit recommended", not a confirmed current defect.
- `unknown_age_audits` — latest audit with NULL `created_at`:
  `audit_age_days=null`, `age_classification="unknown"`, counted separately
  from confirmed stale leads.
- `category_breakdown` — SQL aggregation over latest-audit findings only,
  grouped by actual `SignalDefinition.category` + signal: distinct
  `affected_leads` and separate `finding_count`. Not shortened by `limit`.

## Query strategy & index
A small constant number of bounded SQL queries (~8: summary aggregates,
critical detail/aggregate, high-priority, stale detail/aggregate,
unknown-age detail, category aggregate) — latest-audit/latest-snapshot
selection is done in correlated SQL subqueries, never by loading history
into Python; no N+1. Added composite index
`ix_website_audits_lead_created_id (lead_id, created_at, id)` accelerating
latest-audit selection (`lead_id` equality + `created_at/id` ordering).
`create_all` applies it only to fresh databases; existing installations
should run:
`CREATE INDEX IF NOT EXISTS ix_website_audits_lead_created_id ON website_audits (lead_id, created_at, id);`
(No migration framework exists; queries remain correct without the index.)

## Limitations
- Critical severity currently maps to unreachable-website findings only.
- A lead's latest audit may be failed/blocked; findings reflect that audit.
- Critical findings do not contribute to opportunity scores (excluded in
  Phase 7.3 by design) — sections are complementary, not additive.
- Null-timestamp audits are reported as unknown-age, never assigned a
  fabricated age.

---

# Milestone 3b — Intelligence Dashboard (Frontend)

## Route & data source
Frontend route: `/intelligence` (Sidebar "Overview" → `/intelligence`,
active state via `activeTab="overview"`). The page makes a single fetch on
mount (and on Refresh/Retry) through `getInsights(limit = 10)` in
`apps/web/src/services/api.ts` to
`GET /api/v1/intelligence/insights?limit=10`, using the existing
`API_BASE_URL` and error-handling conventions. No polling, no per-card
requests, no client-side scoring or aggregation — every number, score,
age, and count rendered is the backend value verbatim.

## Sections & semantics
- **Overview metrics** — the six `summary` counts exactly as returned
  (total/scored neutral; critical red; stale amber; unknown-age muted).
- **Critical Findings** — findings from each lead's **latest recorded
  audit** whose *current* `SignalDefinition.severity` is critical.
  Title/explanation come from the current definition
  (`metadata_source="current_definition"`), falling back to
  "Signal metadata unavailable" when null — never invented. This differs
  deliberately from M1 score explanations, which are historically
  snapshotted inside `LeadScoreSnapshot.breakdown` and remain stable.
  Copy states these are recorded-audit findings, not live re-verified defects.
- **Highest Opportunity Scores** — latest persisted snapshots (M2 policy),
  exact scores, snapshot date, algorithm version, and source-audit
  status/date where available. Caption: "Observed website improvement
  opportunities" — scores imply no business quality, revenue, or intent.
- **Stale Audit Evidence** — backend-classified latest audits **strictly
  older than 90 days** (exactly 90 is not stale), showing the real
  `audit_age_days` and latest-snapshot metadata. Means "re-audit
  recommended", never "currently broken".
- **Unknown Audit Age** — latest audits with a null timestamp, labelled
  "Audit age unknown"; no age is fabricated or shown as zero.
- **Category Breakdown** — backend SQL aggregation over **all severities**
  on latest audits (distinct affected leads + finding counts), explicitly
  distinguished in UI copy from the critical-only section.
- Insight rows link to the generic `/leads` page. **Per-lead deep links
  are not implemented.**

## States & responsiveness
Loading spinner, error banner with Retry, and per-section empty states for
critical findings, high scores, stale, unknown-age, and categories; null
metadata/timestamps/score fields degrade to explicit fallbacks. Layout is
responsive within the existing dark zinc design system: metrics grid
2 → 3 → 6 columns, wrapping rows with `break-words` protection for long
business names/explanations, keyboard-visible focus rings on links/buttons.

## Release verification note
- `npm run lint`: passed.
- `npm run build`: passed.
- **Browser-level desktop/mobile visual verification: NOT yet performed.**

---

# Phase 7.5 — Automatic Scoring Pipeline Integration

## Production flow
`WebsiteAuditService.run_audit` now runs three isolated transactions:
1. **Transaction A** — fetch + persist `WebsiteAudit` (existing behaviour).
2. **Transaction B** — `IntelligenceService.detect_opportunities_for_audit`
   in its own session (existing behaviour).
3. **Transaction C** — only after successful detection,
   `ScoringService.score_lead(lead_id, audit_id=<just-created audit>)`
   in its own sessions; persists the `LeadScoreSnapshot`.

`ScoringService.score_lead()`/`calculate_score()` gained an optional
backward-compatible `audit_id` parameter. When supplied, the audit is
fetched by exact ID **and** lead_id — a concurrent newer audit cannot
redirect the calculation, and another lead's audit yields the existing
UNAVAILABLE result. Without `audit_id`, established latest-audit
selection is unchanged. No new endpoint; no scoring-formula changes.

## Failure isolation
- Audit fetch/persist failure: existing behaviour; detection/scoring never run.
- Detection failure: audit preserved, error logged, **no scoring attempted**
  (never score incomplete detection), audit response unchanged (201).
- Scoring failure: audit and committed `DetectedOpportunity` rows preserved,
  only scoring writes roll back (own sessions), failure logged with
  `lead_id` + `audit_id` context, audit response stays successful (201).
  A later `score_lead(lead_id, audit_id=...)` retry is idempotent via the
  `(audit_id, algorithm_version)` unique constraint:
  - **Sequential retries** find the existing snapshot (same `audit_id` +
    `algorithm_version`) and reuse/return it without creating a duplicate.
  - The unique constraint **prevents duplicate snapshot rows** in all cases.
  - **Genuinely simultaneous** scoring attempts can both pass the initial
    existence check before either commits; the losing insert then raises
    `IntegrityError`, which is rolled back and logged by the audit
    orchestration as a nonfatal scoring failure (the audit response
    remains successful). The losing caller does not automatically receive
    the winner's snapshot — a subsequent retry reuses the committed one.
- Clean audits legitimately persist score-0 `complete` snapshots per
  Phase 7.3 semantics.

---

# Phase 8.3.1 — Google Maps Provider Migration

## Map provider
`/map` uses the Google Maps JavaScript API (`@googlemaps/js-api-loader`,
`@googlemaps/markerclusterer`): `AdvancedMarkerElement` pins (blue =
website listed, amber = no website listed, grey = unknown; violet/enlarged
when selected) clustered by `MarkerClusterer` with a custom
blue→violet count renderer. Leaflet/OSM tiles are no longer used for the
basemap; **business discovery data still comes from the existing OSM
backend API** (attribution retained in the page footer). Markers render
only for businesses with real API-returned coordinates; others remain in
the results list marked "Location not mapped".

## API key configuration
Browser key from `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY` (see
`apps/web/.env.example`): create a Browser/HTTP-referrer key in Google
Cloud Console, restrict it to the **Maps JavaScript API only** and to
authorized website referrers (e.g. `http://localhost:3000/*`, your
production domain), and enable billing. `DEMO_MAP_ID` is used unless
`NEXT_PUBLIC_GOOGLE_MAP_ID` is set (configure a Cloud-based Map ID to
apply dark styling to the basemap itself). Missing key → setup guidance
overlay (search/list still work; no silent OSM fallback, no fabricated
map). Invalid key / disabled API / missing billing → visible auth-failure
message via Google's `gm_authFailure` hook and loader error handling.

## External action
The selected-business panel includes **View on Google Maps ↗**
(`https://www.google.com/maps/search/?api=1&query=lat,lng` with real
coordinates, or encoded name/address/city fallback), opened in a new tab
with `rel="noopener noreferrer"`. This works without any API key.
