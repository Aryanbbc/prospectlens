# Phase 7.3: Explainable Prospect Opportunity Scoring Engine

## Purpose
The Scoring Engine provides a deterministic, explainable 0–100 Prospect Opportunity Score for a lead, based on verified website audit evidence.

**Important:** This score represents *observed technical improvement opportunities* and must NOT be interpreted as a measure of business quality, revenue, popularity, intent, or guaranteed commercial value.

## Scoring Methodology

### Signal Detection & Weights
Signals are evaluated based on their severity:
- **Critical**: 35 points
- **High**: 30 points
- **Medium**: 15 points
- **Low**: 5 points
- **Informational**: 0 points

### Freshness Factors
Audits degrade in value over time:
- 0–30 days: 1.0 multiplier
- >30–90 days: 0.5 multiplier
- >90 days: 0.0 multiplier (excluded)

### Confidence Handling
Confidence levels in detection evidence impact the score:
- **High**: 1.0 factor
- **Medium**: 0.5 factor
- **Low/Unknown**: Excluded

### Aggregation & Deduplication
- **Strongest Contribution**: Per category, the signal with the highest weighted score is used. This prevents double-counting redundant signals within the same category.
- **Deduplication**: Only the first detected occurrence of a signal for a specific audit is counted.

## Snapshot & Explainability
Scores are persisted as `LeadScoreSnapshot` records. This ensures:
- **Idempotency**: Same audit + same algorithm version returns an existing snapshot.
- **History**: A new audit for the same lead creates a *new* snapshot.
- **Reproducibility**: The `breakdown` JSON field stores the exact calculation parameters. As of Phase 7.4 M1 remediation, each `signals_considered` entry also snapshots the signal `title`/`explanation` (and `metadata_source="snapshot"`) at scoring time, so later `SignalDefinition` edits cannot rewrite historical explanations. Legacy snapshots without captured metadata are surfaced by the API with `null` title/explanation and `metadata_source="unavailable"` rather than being silently enriched from current definitions.
- **Category vs raw total**: `calculation.raw_total` aggregates all signal contributions, while `category_totals` reports only the strongest contribution per category. The final score derives from `raw_total`, capped at 100.

## Architecture
- **Two-Tier Transaction**: Audit persistence (Transaction A) is independent of signal evaluation and scoring (Transaction B).
- **Startup Seeding**: Signal definitions are seeded on application startup with UPSERT protection.
- **Uniqueness**: Database constraints on `(audit_id, signal_id)` prevent duplicate detections, and `(audit_id, algorithm_version)` prevents duplicate snapshots.
