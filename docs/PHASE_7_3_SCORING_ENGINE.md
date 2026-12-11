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
- **Reproducibility**: The `breakdown` JSON field stores the exact calculation parameters.

## Architecture
- **Two-Tier Transaction**: Audit persistence (Transaction A) is independent of signal evaluation and scoring (Transaction B).
- **Startup Seeding**: Signal definitions are seeded on application startup with UPSERT protection.
- **Uniqueness**: Database constraints on `(audit_id, signal_id)` prevent duplicate detections, and `(audit_id, algorithm_version)` prevents duplicate snapshots.
