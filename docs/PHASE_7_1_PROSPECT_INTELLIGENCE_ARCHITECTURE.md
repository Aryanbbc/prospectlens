# Prospect Intelligence Architecture (Phase 7.1)

## 1. Executive Summary
This document outlines the architecture for a Prospect Intelligence system designed for ProspectLens. The system will layer an evidence-based intelligence layer on top of existing website audits, helping users identify actionable service opportunities (e.g., missing HTTPS, missing mobile optimization) without making unsupported claims about business quality or revenue.

## 2. Existing Architecture Assessment
The current system (up to Phase 6.2) successfully:
- Discovers businesses via OpenStreetMap (Nominatim/Overpass).
- Manages leads through a pipeline (`new`, `contacted`, etc.).
- Performs technical website audits (homepage only) using HTTPX, capturing status, reachability, metadata, link counts, and image analysis.
- Stores audit snapshots in a SQLite database linked to `leads`.

The audit system is **not** a full website crawler; it focuses on homepage inspection to ensure performance and respect for target server resources.

## 3. Current Data Flow
1. **Discovery**: OSM -> `BusinessModel`.
2. **Lead Management**: `BusinessModel` + User Data -> `LeadModel`.
3. **Audit**: `LeadModel` (via URL) -> `WebsiteAuditService` -> `WebsiteAuditModel`.
4. **Frontend**: Audit data retrieved via `GET /api/v1/website-audits/{audit_id}` and visualized in `AuditResultView`.

## 4. Intelligence Architecture
We will introduce an **Intelligence Processor** service that runs asynchronously after an audit completes.

```mermaid
graph TD
    A[WebsiteAuditService] -->|Audit Completed| B(Intelligence Processor)
    B -->|Map Audit Data| C[DetectedOpportunity]
    C -->|Calculate| D[ProspectScore]
    D --> E[(Database)]
    E --> F[API Layer]
```

## 5. Signal Catalogue

| Signal ID | Category | Rule | Severity |
| :--- | :--- | :--- | :--- |
| `HTTPS_MISSING` | Security | `is_https == False` | High |
| `MOBILE_VIEWPORT_MISSING` | Mobile | `has_viewport_tag == False` | Medium |
| `SEO_TITLE_MISSING` | SEO | `page_title` is null/empty | Medium |
| `UNREACHABLE` | Availability | `is_reachable == False` | Critical |
| `PAGE_SLOW` | Performance | `response_time_ms` > 2000ms | Medium |

*Note: Signals are only generated if the required data is present. Signals are never generated for "Unknown" or "No website listed" leads.*

## 6. Data Model Proposal
To support intelligence without duplicating massive audit datasets, we will introduce:

```mermaid
erDiagram
    Lead ||--o{ WebsiteAudit : performs
    WebsiteAudit ||--o{ DetectedOpportunity : produces
    Lead ||--o{ LeadScoreSnapshot : has
    DetectedOpportunity }o--|| SignalDefinition : references

    WebsiteAudit {
        int id
        int lead_id
        datetime created_at
    }
    DetectedOpportunity {
        int id
        int audit_id
        string signal_id
        json evidence
    }
    LeadScoreSnapshot {
        int id
        int lead_id
        int score
        json breakdown
        datetime created_at
    }
```

## 7. Scoring Methodology
A deterministic, non-AI approach:
- **Score Range**: 0 (No issues/opportunities) to 100 (Critical/High-value opportunities).
- **Weighting**: Each signal has a base weight (High: 30, Medium: 15, Low: 5).
- **Calculation**: $Score = \frac{\sum (SignalWeights)}{\sum (MaxPossibleWeights)} \times 100$.
- **Explainability**: Every `LeadScoreSnapshot` includes a JSON breakdown mapping signal IDs to their impact on the total score.

## 8. API Contract Proposal
- `GET /api/v1/leads/{lead_id}/intelligence`: Retrieve latest `LeadScoreSnapshot` and active `DetectedOpportunity` signals.
- `POST /api/v1/leads/{lead_id}/intelligence/refresh`: Force re-run of Intelligence Processor for the latest audit.

## 9. Frontend Integration Plan
- Add a new "Intelligence" panel to the Lead details view.
- Visualise the `ProspectScore` as a progress bar or gauge.
- Display `DetectedOpportunity` signals as cards with:
  - Severity indicator.
  - "Why it matters" explanation.
  - Recommended service (e.g., "Implement HTTPS").

## 10. Security and Privacy
- The system processes only publicly available homepage data.
- No PII is collected or processed by the intelligence layer.
- Signals are based on technical metadata, not user behavior.

## 11. Implementation Roadmap (Phase 7.2+)
1. Define `SignalDefinition` and `DetectedOpportunity` models.
2. Implement `IntelligenceProcessor` service.
3. Add API routes for intelligence.
4. Implement frontend UI components.

## 12. Open Decisions and Risks
- **Thresholds**: Response time thresholds (`PAGE_SLOW`) need validation across different regions/network types.
- **Freshness**: If an audit is 6 months old, signals should be marked as "Stale evidence".
