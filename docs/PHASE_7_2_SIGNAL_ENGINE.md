# Opportunity Signal Detection Engine (Phase 7.2 & 7.2.1 Hardening)

## 1. Overview
Phase 7.2 and 7.2.1 harden the deterministic, evidence-based **Opportunity Signal Detection Engine** for ProspectLens. It evaluates historical `WebsiteAudit` records and extracts actionable signals without making external network requests or unsupported assumptions.

## 2. Transaction Architecture & Safety
To ensure absolute reliability, signal detection and website auditing operate across **two independent transaction boundaries**:
- **Transaction A (Audit Persistence)**: The website audit is executed and committed independently. A successfully created `WebsiteAudit` record remains safely persisted even if downstream signal detection fails.
- **Transaction B (Atomic Signal Detection)**: Signal evaluation and persistence run in a separate, dedicated database session. All detected opportunities for an audit are evaluated and committed atomically. If any error occurs, signal changes are rolled back completely without affecting the stored audit.

## 3. Signal Definitions & Startup Seeding
Signal definitions are seeded safely into the database through FastAPI's application startup `lifespan` handler. The seeding mechanism handles potential race conditions and concurrent workers gracefully via unique constraints (`signal_id`).

The engine detects five core signals:
1. **`HTTPS_MISSING` (Security)**: The website was reached successfully but served over unencrypted HTTP (`is_https == False`).
2. **`VIEWPORT_MISSING` (Mobile)**: The website homepage was successfully retrieved and inspected, but lacked the mobile viewport meta tag (`has_viewport_tag == False`).
3. **`SEO_TITLE_MISSING` (SEO)**: The homepage title tag was missing, empty, or whitespace-only (`page_title` is null, empty, or blank).
4. **`WEBSITE_UNREACHABLE` (Availability)**: Connection or reachability failed (`is_reachable == False`), distinguishing genuine connection failures from HTTP error codes (such as 404).
5. **`SLOW_RESPONSE` (Performance)**: The response time exceeded the configured threshold (`response_time_ms > SLOW_RESPONSE_THRESHOLD_MS`).

## 4. Concurrency & Idempotency
- **Database Uniqueness**: A composite unique constraint on `DetectedOpportunity` (`audit_id`, `signal_id`) enforces database-level uniqueness, preventing duplicate findings even under concurrent execution.
- **Idempotency**: Re-running detection on an existing audit is fully idempotent.

## 5. How to Run Tests
Execute the backend test suite including all intelligence hardening tests:
```bash
cd apps/api
python3 -m pytest -v
```
