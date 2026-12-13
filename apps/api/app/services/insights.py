import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from sqlalchemy import func, case
from sqlalchemy.orm import Session

from app.models.business import BusinessModel
from app.models.intelligence import (
    SignalDefinition,
    DetectedOpportunity,
    LeadScoreSnapshot,
)
from app.models.lead import LeadModel
from app.models.website_audit import WebsiteAuditModel

logger = logging.getLogger(__name__)

# Phase 7.3 freshness boundary, reused for stale-evidence classification.
STALE_AFTER_DAYS = 90


class InsightsService:
    """Read-only actionable-intelligence aggregation (Phase 7.4 M3a).

    All selections are performed in SQL with correlated latest-per-lead
    subqueries. This service never calculates scores, never persists
    snapshots, never runs signal detection, and never modifies records.
    Findings are evidence from each lead's latest recorded audit; they are
    not independently re-verified live website defects.
    """

    # ------------------------------------------------------------------
    # Latest-per-lead selectors (SQL-side, deterministic)
    # ------------------------------------------------------------------

    @staticmethod
    def _latest_audit_id(db: Session):
        """Latest audit per lead: any status, created_at DESC NULLS LAST, id DESC."""
        return (
            db.query(WebsiteAuditModel.id)
            .filter(WebsiteAuditModel.lead_id == LeadModel.id)
            .order_by(
                WebsiteAuditModel.created_at.is_(None).asc(),
                WebsiteAuditModel.created_at.desc(),
                WebsiteAuditModel.id.desc(),
            )
            .limit(1)
            .correlate(LeadModel)
            .scalar_subquery()
        )

    @staticmethod
    def _latest_snapshot_id(db: Session):
        """Latest score snapshot per lead — identical policy to M2 listing."""
        return (
            db.query(LeadScoreSnapshot.id)
            .filter(LeadScoreSnapshot.lead_id == LeadModel.id)
            .order_by(LeadScoreSnapshot.created_at.desc(), LeadScoreSnapshot.id.desc())
            .limit(1)
            .correlate(LeadModel)
            .scalar_subquery()
        )

    @staticmethod
    def _aware(value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return None
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)

    # ------------------------------------------------------------------
    # Dashboard payload
    # ------------------------------------------------------------------

    @staticmethod
    def get_insights(db: Session, user_id: str, limit: int = 10, as_of: Optional[datetime] = None) -> Dict[str, Any]:
        # Every query below is rooted at LeadModel and filtered to the
        # authenticated owner; signal definitions stay global reference data.
        now = InsightsService._aware(as_of) or datetime.now(timezone.utc)
        from datetime import timedelta
        cutoff = now - timedelta(days=STALE_AFTER_DAYS)

        latest_audit_id = InsightsService._latest_audit_id(db)
        latest_snapshot_id = InsightsService._latest_snapshot_id(db)

        lead_business = [LeadModel, BusinessModel]
        business_join = BusinessModel.id == LeadModel.business_id

        # --- Summary counts (full eligible dataset, unaffected by limit) ---
        total_leads, scored_leads = (
            db.query(func.count(LeadModel.id), func.count(LeadScoreSnapshot.id))
            .outerjoin(LeadScoreSnapshot, LeadScoreSnapshot.id == latest_snapshot_id)
            .filter(LeadModel.user_id == user_id)
            .one()
        )

        critical_leads_count, critical_findings_count = (
            db.query(
                func.count(func.distinct(DetectedOpportunity.lead_id)),
                func.count(DetectedOpportunity.id),
            )
            .select_from(LeadModel)
            .join(WebsiteAuditModel, (WebsiteAuditModel.id == latest_audit_id) & (WebsiteAuditModel.lead_id == LeadModel.id))
            .join(DetectedOpportunity, DetectedOpportunity.audit_id == WebsiteAuditModel.id)
            .join(SignalDefinition, SignalDefinition.signal_id == DetectedOpportunity.signal_id)
            .filter(SignalDefinition.severity == "critical")
            .filter(LeadModel.user_id == user_id)
            .one()
        )

        stale_count_raw, unknown_count_raw = (
            db.query(
                func.coalesce(
                    func.sum(case((WebsiteAuditModel.created_at < cutoff, 1), else_=0)), 0
                ),
                func.coalesce(
                    func.sum(case((WebsiteAuditModel.created_at.is_(None), 1), else_=0)), 0
                ),
            )
            .select_from(LeadModel)
            .join(WebsiteAuditModel, (WebsiteAuditModel.id == latest_audit_id) & (WebsiteAuditModel.lead_id == LeadModel.id))
            .filter(LeadModel.user_id == user_id)
            .one()
        )
        critical_rows = (
            db.query(LeadModel, BusinessModel, WebsiteAuditModel, DetectedOpportunity, SignalDefinition)
            .join(BusinessModel, business_join)
            .join(WebsiteAuditModel, WebsiteAuditModel.id == latest_audit_id)
            .join(DetectedOpportunity, DetectedOpportunity.audit_id == WebsiteAuditModel.id)
            .join(SignalDefinition, SignalDefinition.signal_id == DetectedOpportunity.signal_id)
            .filter(SignalDefinition.severity == "critical")
            .filter(LeadModel.user_id == user_id)
            .order_by(
                WebsiteAuditModel.created_at.is_(None).asc(),
                WebsiteAuditModel.created_at.desc(),
                LeadModel.id.asc(),
                DetectedOpportunity.signal_id.asc(),
            )
            .limit(limit)
            .all()
        )
        critical_findings = [
            {
                "lead_id": lead.id,
                "business_name": biz.name,
                "business_city": biz.city,
                "audit_id": audit.id,
                "audit_status": audit.status,
                "audit_created_at": audit.created_at,
                "signal_id": opp.signal_id,
                "title": definition.title,
                "explanation": definition.explanation,
                "severity": definition.severity,
                "category": definition.category,
                "metadata_source": "current_definition",
                "evidence": opp.evidence,
                "detected_at": opp.detected_at,
            }
            for lead, biz, audit, opp, definition in critical_rows
        ]

        # --- Highest opportunity scores (latest snapshot, score > 0) ---
        high_rows = (
            db.query(LeadModel, BusinessModel, LeadScoreSnapshot, WebsiteAuditModel)
            .join(BusinessModel, business_join)
            .join(LeadScoreSnapshot, LeadScoreSnapshot.id == latest_snapshot_id)
            .outerjoin(WebsiteAuditModel, WebsiteAuditModel.id == LeadScoreSnapshot.audit_id)
            .filter(LeadScoreSnapshot.score.isnot(None), LeadScoreSnapshot.score > 0)
            .filter(LeadModel.user_id == user_id)
            .order_by(LeadScoreSnapshot.score.desc(), LeadModel.id.asc())
            .limit(limit)
            .all()
        )
        high_priority_leads = [
            {
                "lead_id": lead.id,
                "business_name": biz.name,
                "business_city": biz.city,
                "opportunity_score": snapshot.score,
                "score_status": snapshot.status,
                "snapshot_id": snapshot.id,
                "algorithm_version": snapshot.algorithm_version,
                "snapshot_created_at": snapshot.created_at,
                "source_audit_id": snapshot.audit_id,
                "source_audit_created_at": audit.created_at if audit else None,
                "source_audit_status": audit.status if audit else None,
            }
            for lead, biz, snapshot, audit in high_rows
        ]

        # --- Stale / unknown-age latest audits ---
        def _audit_rows(stale: bool):
            q = (
                db.query(LeadModel, BusinessModel, WebsiteAuditModel, LeadScoreSnapshot)
                .join(BusinessModel, business_join)
                .join(WebsiteAuditModel, WebsiteAuditModel.id == latest_audit_id)
                .outerjoin(LeadScoreSnapshot, LeadScoreSnapshot.id == latest_snapshot_id)
                .filter(LeadModel.user_id == user_id)
            )
            if stale:
                q = q.filter(WebsiteAuditModel.created_at.isnot(None),
                             WebsiteAuditModel.created_at < cutoff)
                q = q.order_by(WebsiteAuditModel.created_at.asc(), LeadModel.id.asc())
            else:
                q = q.filter(WebsiteAuditModel.created_at.is_(None))
                q = q.order_by(LeadModel.id.asc())
            return q.limit(limit).all()

        def _audit_entry(row, classification):
            lead, biz, audit, snapshot = row
            created = InsightsService._aware(audit.created_at)
            age_days = (
                round((now - created).total_seconds() / 86400.0, 1)
                if created is not None else None
            )
            return {
                "lead_id": lead.id,
                "business_name": biz.name,
                "business_city": biz.city,
                "audit_id": audit.id,
                "audit_status": audit.status,
                "audit_created_at": audit.created_at,
                "audit_age_days": age_days,
                "age_classification": classification,
                "latest_score": snapshot.score if snapshot else None,
                "latest_score_status": snapshot.status if snapshot else None,
                "latest_snapshot_id": snapshot.id if snapshot else None,
                "latest_algorithm_version": snapshot.algorithm_version if snapshot else None,
                "latest_snapshot_created_at": snapshot.created_at if snapshot else None,
            }

        stale_audits = [_audit_entry(r, "stale") for r in _audit_rows(stale=True)]
        unknown_age_audits = [_audit_entry(r, "unknown") for r in _audit_rows(stale=False)]

        # --- Category breakdown (latest audits only, SQL aggregation) ---
        category_rows = (
            db.query(
                SignalDefinition.category,
                DetectedOpportunity.signal_id,
                SignalDefinition.title,
                SignalDefinition.severity,
                func.count(func.distinct(DetectedOpportunity.lead_id)),
                func.count(DetectedOpportunity.id),
            )
            .select_from(LeadModel)
            .join(WebsiteAuditModel, (WebsiteAuditModel.id == latest_audit_id) & (WebsiteAuditModel.lead_id == LeadModel.id))
            .join(DetectedOpportunity, DetectedOpportunity.audit_id == WebsiteAuditModel.id)
            .join(SignalDefinition, SignalDefinition.signal_id == DetectedOpportunity.signal_id)
            .filter(LeadModel.user_id == user_id)
            .group_by(
                SignalDefinition.category,
                DetectedOpportunity.signal_id,
                SignalDefinition.title,
                SignalDefinition.severity,
            )
            .order_by(
                func.count(func.distinct(DetectedOpportunity.lead_id)).desc(),
                SignalDefinition.category.asc(),
                DetectedOpportunity.signal_id.asc(),
            )
            .all()
        )
        category_breakdown = [
            {
                "category": category,
                "signal_id": signal_id,
                "title": title,
                "severity": severity,
                "affected_leads": affected_leads,
                "finding_count": finding_count,
            }
            for category, signal_id, title, severity, affected_leads, finding_count in category_rows
        ]

        return {
            "generated_at": now,
            "summary": {
                "total_leads": int(total_leads),
                "scored_leads": int(scored_leads),
                "critical_leads": int(critical_leads_count),
                "critical_findings": int(critical_findings_count),
                "stale_audit_leads": int(stale_count_raw or 0),
                "unknown_audit_age_leads": int(unknown_count_raw or 0),
            },
            "critical_findings": critical_findings,
            "high_priority_leads": high_priority_leads,
            "stale_audits": stale_audits,
            "unknown_age_audits": unknown_age_audits,
            "category_breakdown": category_breakdown,
        }


insights_service = InsightsService()
