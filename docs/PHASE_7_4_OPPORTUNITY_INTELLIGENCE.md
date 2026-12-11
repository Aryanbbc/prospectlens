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
