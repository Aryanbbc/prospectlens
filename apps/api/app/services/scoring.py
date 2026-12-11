import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional

from app.core.database import SessionLocal
from app.core.config import settings
from app.models.intelligence import LeadScoreSnapshot, DetectedOpportunity, SignalDefinition
from app.models.website_audit import WebsiteAuditModel, WebsiteAuditStatusEnum
from app.models.lead import LeadModel

logger = logging.getLogger(__name__)

# Provisional severity weights (Phase 7.3 provisional values)
SEVERITY_WEIGHTS: Dict[str, int] = {
    "critical": 35,
    "high": 30,
    "medium": 15,
    "low": 5,
    "informational": 0,
}

# Provisional freshness thresholds (in days)
FRESH_FACTOR_30_DAYS: float = 1.0
FRESH_FACTOR_90_DAYS: float = 0.5

# Signals that are "eligible" to contribute to the score.
# Signals whose category or semantics fall outside the improvement-opportunity scope
# are marked ineligible.
ELIGIBLE_SIGNALS: set = {"HTTPS_MISSING", "VIEWPORT_MISSING", "SEO_TITLE_MISSING", "SLOW_RESPONSE"}


class ScoringStatus:
    """Status values for a calculated score."""
    COMPLETE = "complete"
    PARTIAL = "partial"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


class ScoringService:
    """Deterministic, explainable prospect opportunity scoring engine.

    Calculates a 0–100 Prospect Opportunity Score based on verified
    WebsiteAudit evidence. The score represents observed improvement
    opportunities; it does NOT represent business quality, revenue,
    popularity, intent, or guaranteed value.
    """

    # ------------------------------------------------------------------
    # Audit selection
    # ------------------------------------------------------------------

    @staticmethod
    def _pick_source_audit(lead_id: int, db) -> Optional[WebsiteAuditModel]:
        """Pick the most recent audit for a lead (any status).

        Rules:
        - No audit -> return None (score becomes UNAVAILABLE).
        - Latest audit is the one with the greatest `created_at`
          (ties resolved by database row order); a failed/unreachable
          latest audit is still returned and handled by the caller.
        """
        audits = (
            db.query(WebsiteAuditModel)
            .filter(WebsiteAuditModel.lead_id == lead_id)
            .order_by(WebsiteAuditModel.created_at.desc())
            .all()
        )
        if not audits:
            return None

        # The spec (rule 3) states an unreachable website must not be treated
        # as proof that its SEO or mobile checks failed.  We still return the
        # audit so the caller can decide, but we mark the score accordingly.
        return audits[0]

    # ------------------------------------------------------------------
    # Scoring logic
    # ------------------------------------------------------------------

    @staticmethod
    def _calculate_evidence_freshness(
        audit: WebsiteAuditModel,
        as_of: Optional[datetime] = None,
    ) -> float:
        """Return a freshness factor in [0, 1] based on the audit timestamp.

        Provisional rules:
        - 0–30 days        : 1.0
        - >30 and <=90 days: 0.5
        - >90 days         : 0.0 (excluded)
        """
        now = as_of or datetime.now(timezone.utc)

        # Ensure compatible datetime types for subtraction
        created = audit.created_at
        if created is not None:
            # If created is naive, make it aware (UTC); if now is naive, keep as-is
            if created.tzinfo is None:
                from datetime import timezone as dt_timezone
                created = created.replace(tzinfo=dt_timezone.utc)
            # If now is naive (unlikely but handle), make it aware
            if now.tzinfo is None:
                now = now.replace(tzinfo=datetime.now(timezone.utc).tzinfo)  # type: ignore

        if created is None:
            # Missing timestamp -> cannot be treated as fresh evidence
            return 0.0

        age_days = (now - created).total_seconds() / 86400.0
        if age_days <= 30:
            return FRESH_FACTOR_30_DAYS
        if age_days <= 90:
            return FRESH_FACTOR_90_DAYS
        return 0.0

    @staticmethod
    def _signal_contribution(
        signal_id: str,
        severity: str,
        confidence: str,
        freshness_factor: float,
    ) -> Optional[Dict[str, Any]]:
        """Calculate the contribution of a single signal.

        Returns a dict describing the contribution or None if the signal
        is ineligible.
        """
        if signal_id not in ELIGIBLE_SIGNALS:
            return None

        base_points = SEVERITY_WEIGHTS.get(severity, 0)
        if base_points == 0 and severity not in SEVERITY_WEIGHTS:
            # Unknown severity -> exclude silently
            return None

        # Confidence eligibility:
        # - High confidence: always eligible (factor = 1.0)
        # - Medium confidence: eligible with factor 0.5
        # - Low/Unknown confidence: excluded
        confidence_factor: float
        if confidence == "high":
            confidence_factor = 1.0
        elif confidence == "medium":
            confidence_factor = 0.5
        else:
            # Low or Unknown -> not eligible
            return None

        contribution = base_points * freshness_factor * confidence_factor
        return {
            "signal_id": signal_id,
            "severity": severity,
            "confidence": confidence,
            "base_points": base_points,
            "freshness_factor": freshness_factor,
            "confidence_factor": confidence_factor,
            "contribution": round(contribution, 2),
        }

    # ------------------------------------------------------------------
    # Category aggregation
    # ------------------------------------------------------------------

    @staticmethod
    def _aggregate_by_category(
        contributions: List[Dict[str, Any]],
    ) -> Dict[str, Dict[str, Any]]:
        """Group signal contributions by category and apply aggregation.

        For Phase 7.3 we prefer the strongest eligible contribution within
        a category rather than blindly summing duplicate descriptions.
        """
        by_cat: Dict[str, List[Dict[str, Any]]] = {}
        for c in contributions:
            # Each signal definition has a category; we look it up via the
            # stored evidence or default based on signal_id conventions.
            # Since DetectedOpportunity stores signal_id, we rely on the
            # signal_id-to-category mapping that is established at seed time.
            cat_map = {
                "HTTPS_MISSING": "security",
                "VIEWPORT_MISSING": "mobile",
                "SEO_TITLE_MISSING": "seo",
                "WEBSITE_UNREACHABLE": "availability",
                "SLOW_RESPONSE": "performance",
            }
            category = cat_map.get(c["signal_id"], "other")

            by_cat.setdefault(category, []).append(c)

        aggregates: Dict[str, Dict[str, Any]] = {}
        for category, signals in by_cat.items():
            # Prefer the strongest contribution (highest points) within the
            # category. This prevents double-counting the same underlying
            # issue when multiple signals describe it.
            strongest = max(signals, key=lambda s: s["contribution"])
            aggregates[category] = {
                "signals": [s["signal_id"] for s in signals],
                "contribution": strongest["contribution"],
                "details": {
                    s["signal_id"]: {
                        "severity": s["severity"],
                        "confidence": s["confidence"],
                        "contribution": s["contribution"],
                    }
                    for s in signals
                },
            }
        return aggregates

    # ------------------------------------------------------------------
    # Score calculation
    # ------------------------------------------------------------------

    @staticmethod
    def calculate_score(
        lead_id: int,
        as_of: Optional[datetime] = None,
        audit_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Calculate the prospect opportunity score for a lead.

        Returns a structured result dict containing the final score,
        status, breakdown, and all supporting information required for
        explainability.
        """
        from app.services.intelligence import intelligence_service

        db = SessionLocal()
        try:
            # 1. Identify the source audit. When audit_id is given, score
            # exactly that audit (must belong to this lead) so a concurrent
            # newer audit cannot redirect the calculation; otherwise use
            # the established latest-audit selection.
            if audit_id is not None:
                audit = (
                    db.query(WebsiteAuditModel)
                    .filter(
                        WebsiteAuditModel.id == audit_id,
                        WebsiteAuditModel.lead_id == lead_id,
                    )
                    .first()
                )
            else:
                audit = ScoringService._pick_source_audit(lead_id, db)
            if audit is None:
                return {
                    "score": 0,
                    "status": ScoringStatus.UNAVAILABLE,
                    "source_audit_id": None,
                    "algorithm_version": "1.0.0",
                    "calculation_timestamp": datetime.now(timezone.utc).isoformat(),
                    "audit_age_days": None,
                    "signals_considered": [],
                    "signals_excluded": [],
                    "category_totals": {},
                    "excluded_reasons": ["no_source_audit"],
                    "calculation": {
                        "raw_total": 0,
                        "cap": 100,
                        "final_score": 0,
                    },
                }

            # 2. Determine freshness
            freshness_factor = ScoringService._calculate_evidence_freshness(
                audit, as_of=as_of
            )
            # Calculate audit age consistently (handle naive/aware datetime mismatch)
            created = audit.created_at
            if created is None:
                audit_age_days = None
            else:
                if created.tzinfo is None:
                    from datetime import timezone as dt_tz
                    created_aware = created.replace(tzinfo=dt_tz.utc)
                else:
                    created_aware = created
                now_aware = datetime.now(timezone.utc)
                audit_age_days = round(
                    (now_aware - created_aware).total_seconds() / 86400.0,
                    1,
                )

            # If the audit is very old, the score becomes STALE
            if freshness_factor == 0.0 and audit_age_days is not None:
                # Still try to compute for historical snapshot, but status = STALE
                pass

            # 3. Evaluate signals from this audit
            # We read detected opportunities linked to this audit_id
            detected = (
                db.query(DetectedOpportunity)
                .filter(DetectedOpportunity.audit_id == audit.id)
                .all()
            )

            # 4. Build contributions, handle eligibility & confidence
            all_contributions: List[Dict[str, Any]] = []
            signals_considered: List[Dict[str, Any]] = []
            signals_excluded: List[Dict[str, Any]] = []

            # Track which signal_ids we've already processed to deduplicate
            processed_signal_ids: set = set()

            for opp in detected:
                signal_id = opp.signal_id

                # Deduplicate: skip if we've already processed this signal_id
                if signal_id in processed_signal_ids:
                    signals_excluded.append(
                        {
                            "signal_id": signal_id,
                            "reason": "duplicate_signal_id",
                            "evidence_reference": opp.evidence,
                        }
                    )
                    continue
                processed_signal_ids.add(signal_id)

                # Determine eligibility
                if signal_id not in ELIGIBLE_SIGNALS:
                    signals_excluded.append(
                        {
                            "signal_id": signal_id,
                            "reason": "ineligible_signal",
                        }
                    )
                    continue

                # Determine confidence from evidence
                evidence = opp.evidence or {}
                confidence = str(evidence.get("confidence", "high")).lower()  # Default to "high" when not specified

                # Map signal_id to severity via SignalDefinition
                sig_def = (
                    db.query(SignalDefinition)
                    .filter(SignalDefinition.signal_id == signal_id)
                    .first()
                )
                severity = sig_def.severity if sig_def else "medium"

                contrib = ScoringService._signal_contribution(
                    signal_id=signal_id,
                    severity=severity,
                    confidence=confidence,
                    freshness_factor=freshness_factor,
                )

                if contrib is None:
                    # Not eligible (low/unknown confidence or unknown severity)
                    signals_excluded.append(
                        {
                            "signal_id": signal_id,
                            "reason": "ineligible_by_confidence_or_severity",
                            "severity": severity,
                        }
                    )
                    continue

                all_contributions.append(contrib)
                signals_considered.append(
                    {
                        "signal_id": signal_id,
                        # Snapshot human-readable metadata at scoring time so
                        # later SignalDefinition edits cannot rewrite history.
                        # Explicit nulls when no definition was available.
                        "title": sig_def.title if sig_def else None,
                        "explanation": sig_def.explanation if sig_def else None,
                        "metadata_source": "snapshot",
                        "severity": severity,
                        "confidence": confidence,
                        "base_points": contrib["base_points"],
                        "freshness_factor": freshness_factor,
                        "confidence_factor": contrib["confidence_factor"],
                        "contribution": contrib["contribution"],
                        "eligible": True,
                    }
                )

            # 5. Category aggregation
            category_totals = ScoringService._aggregate_by_category(all_contributions)

            # 6. Compute final score = sum of category contributions, capped at 100
            raw_total = sum(c["contribution"] for c in all_contributions)
            final_score = min(round(raw_total), 100)

            # 7. Determine status
            # Rules (applied in order of precedence):
            #   1. Stale: source evidence too old to support active score (>90 days)
            #   2. Complete: no eligible findings and full audit
            #   3. Partial: some opportunities established but evidence limited (e.g., missing metrics)
            #   4. Unavailable: no source audit
            #
            # STALE takes precedence: if freshness_factor is 0 (audit >90 days),
            # the status is STALE regardless of other factors, because the evidence
            # is too old to support an active score.
            _has_eligible_signals = len(all_contributions) > 0
            _has_complete_audit = audit.status == WebsiteAuditStatusEnum.COMPLETED.value
            _has_incomplete_evidence = (
                audit.page_title is None
                or audit.has_viewport_tag is False
                or audit.is_https is None
            )
            if freshness_factor == 0.0 and audit_age_days is not None and audit_age_days > 90:
                status = ScoringStatus.STALE
                final_score = 0
            elif freshness_factor == 0.0 and _has_complete_audit:
                # Audit is old but within 90-day boundary edge case
                # Treat as stale if no eligible signals can contribute meaningfully
                status = ScoringStatus.STALE
                final_score = 0
            elif not _has_eligible_signals and _has_complete_audit:
                status = ScoringStatus.COMPLETE
                final_score = 0
            elif _has_eligible_signals and not _has_complete_audit:
                status = ScoringStatus.PARTIAL
            elif _has_eligible_signals and _has_complete_audit and _has_incomplete_evidence:
                # Complete audit with some missing evidence -> PARTIAL
                status = ScoringStatus.PARTIAL
            else:
                status = ScoringStatus.COMPLETE

            # Do not override STALE status with partial score logic
            # The following check only applies when status is not STALE
            if status != ScoringStatus.STALE and final_score == 0 and _has_eligible_signals:
                status = ScoringStatus.PARTIAL

            result = {
                "score": final_score,
                "status": status,
                "source_audit_id": audit.id,
                "algorithm_version": "1.0.0",
                "calculation_timestamp": datetime.now(timezone.utc).isoformat(),
                "audit_age_days": audit_age_days,
                "signals_considered": signals_considered,
                "signals_excluded": signals_excluded,
                "category_totals": category_totals,
                "excluded_reasons": [
                    r.get("reason", "unknown") for r in signals_excluded
                ],
                "calculation": {
                    "raw_total": raw_total,
                    "cap": 100,
                    "final_score": final_score,
                },
            }

            return result

        finally:
            db.close()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    @staticmethod
    def persist_snapshot(
        lead_id: int,
        result: Dict[str, Any],
        audit: Optional[WebsiteAuditModel] = None,
        config_fingerprint: Optional[Dict[str, Any]] = None,
    ) -> LeadScoreSnapshot:
        """Persist a LeadScoreSnapshot for the calculated score.

        Idempotency strategy:
        - We use (audit_id, algorithm_version) as a unique key.
        - If a snapshot already exists for the same audit + algorithm version,
          we return the existing snapshot without overwriting historical data.
        - A *new* audit for the same lead creates a *new* snapshot, preserving
          history.
        - If no audit is associated (UNAVAILABLE status), we still persist
          but set audit_id to None.
        """
        db = SessionLocal()
        try:
            # Determine the audit_id to use for idempotency
            stored_audit_id = audit.id if audit else None
            algo_version = result.get("algorithm_version", "1.0.0")

            # Check for existing snapshot with same (audit_id, algorithm_version)
            existing = (
                db.query(LeadScoreSnapshot)
                .filter(
                    LeadScoreSnapshot.audit_id == stored_audit_id,
                    LeadScoreSnapshot.algorithm_version == algo_version,
                )
                .first()
            )

            if existing is not None:
                # Idempotent retry: return existing snapshot without overwriting.
                logger.info(
                    "Returning existing score snapshot (audit_id=%s, algo=%s)",
                    stored_audit_id,
                    algo_version,
                )
                return existing

            # Create new snapshot
            snapshot = LeadScoreSnapshot(
                lead_id=lead_id,
                audit_id=stored_audit_id,
                score=result["score"],
                status=result["status"],
                algorithm_version=algo_version,
                breakdown=result,
                config_snapshot=config_fingerprint or {},
                created_at=datetime.now(timezone.utc),
            )

            db.add(snapshot)
            db.commit()
            db.refresh(snapshot)
            return snapshot

        except Exception as e:
            db.rollback()
            logger.error("Failed to persist score snapshot: %s", str(e))
            raise
        finally:
            db.close()

    @staticmethod
    def get_latest_snapshot(lead_id: int, db) -> Optional[LeadScoreSnapshot]:
        """Retrieve the latest score snapshot for a lead."""
        return (
            db.query(LeadScoreSnapshot)
            .filter(LeadScoreSnapshot.lead_id == lead_id)
            .order_by(LeadScoreSnapshot.created_at.desc())
            .first()
        )

    # ------------------------------------------------------------------
    # Public API: score a lead
    # ------------------------------------------------------------------

    @staticmethod
    def score_lead(
        lead_id: int,
        as_of: Optional[datetime] = None,
        config_fingerprint: Optional[Dict[str, Any]] = None,
        audit_id: Optional[int] = None,
    )-> Dict[str, Any]:
        """Full scoring pipeline: calculate + persist.

        Returns the structured result dict, and also persists a
        LeadScoreSnapshot (idempotent w.r.t. same audit+algorithm).
        """
        # Step 1: Calculate the score (calculate_score internally creates its own session)
        result = ScoringService.calculate_score(lead_id, as_of=as_of, audit_id=audit_id)

        # Step 2: Persist the snapshot (idempotent)
        # We need a fresh session for persistence
        from app.core.database import SessionLocal as _SL
        db = _SL()
        try:
            # Re-query the audit to associate with the snapshot
            audit_id = result.get("source_audit_id")
            audit = None
            if audit_id is not None:
                audit = db.query(WebsiteAuditModel).filter(
                    WebsiteAuditModel.id == audit_id
                ).first()

            ScoringService.persist_snapshot(
                lead_id=lead_id,
                result=result,
                audit=audit,
                config_fingerprint=config_fingerprint,
            )
        finally:
            db.close()

        return result