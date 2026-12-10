import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timezone

from app.models.website_audit import WebsiteAuditModel, WebsiteAuditStatusEnum
from app.models.intelligence import SignalDefinition, DetectedOpportunity
from app.core.database import SessionLocal
from app.core.config import settings

logger = logging.getLogger(__name__)

INITIAL_SIGNALS = [
    {
        "signal_id": "HTTPS_MISSING",
        "category": "security",
        "title": "Missing HTTPS / TLS Security",
        "explanation": "The website is served over unencrypted HTTP, leaving data transfers vulnerable.",
        "severity": "high",
    },
    {
        "signal_id": "VIEWPORT_MISSING",
        "category": "mobile",
        "title": "Missing Mobile Viewport Meta Tag",
        "explanation": "The homepage lacks a viewport tag, which may cause display issues on mobile devices.",
        "severity": "medium",
    },
    {
        "signal_id": "SEO_TITLE_MISSING",
        "category": "seo",
        "title": "Missing Page Title",
        "explanation": "The homepage does not define a title tag, impacting SEO and search index visibility.",
        "severity": "medium",
    },
    {
        "signal_id": "WEBSITE_UNREACHABLE",
        "category": "availability",
        "title": "Website Connection Failed",
        "explanation": "The website was unreachable during the inspection.",
        "severity": "critical",
    },
    {
        "signal_id": "SLOW_RESPONSE",
        "category": "performance",
        "title": "Slow Response Time",
        "explanation": "The website homepage took longer to respond than the defined threshold.",
        "severity": "medium",
    },
]

class IntelligenceService:
    ALGORITHM_VERSION = "1.0.0"

    def seed_signal_definitions(self, db: Session):
        """Ensure all standard signal definitions exist in the database safely, handling concurrency."""
        for sig_data in INITIAL_SIGNALS:
            existing = db.query(SignalDefinition).filter(SignalDefinition.signal_id == sig_data["signal_id"]).first()
            if not existing:
                try:
                    sig = SignalDefinition(**sig_data)
                    db.add(sig)
                    db.commit()
                except IntegrityError:
                    db.rollback()
                except Exception as e:
                    db.rollback()
                    logger.error("Error seeding signal definition %s: %s", sig_data["signal_id"], str(e))

    def detect_opportunities_for_audit(self, audit_id: int) -> List[DetectedOpportunity]:
        """
        Independent Transaction B: Evaluates a WebsiteAuditModel in a separate session
        and atomically persists DetectedOpportunity records.
        If any error occurs, rolls back signal changes without affecting the committed audit.
        """
        db = SessionLocal()
        try:
            audit = db.query(WebsiteAuditModel).filter(WebsiteAuditModel.id == audit_id).first()
            if not audit:
                return []

            # Ensure signal definitions exist
            self.seed_signal_definitions(db)

            detected = []

            # 1. HTTPS_MISSING
            if audit.status == WebsiteAuditStatusEnum.COMPLETED.value and audit.is_reachable:
                if not audit.is_https:
                    detected.append({
                        "signal_id": "HTTPS_MISSING",
                        "evidence": {"is_https": False, "requested_url": audit.requested_url}
                    })

            # 2. VIEWPORT_MISSING
            if audit.status == WebsiteAuditStatusEnum.COMPLETED.value and audit.is_reachable:
                if not audit.has_viewport_tag:
                    detected.append({
                        "signal_id": "VIEWPORT_MISSING",
                        "evidence": {"has_viewport_tag": False}
                    })

            # 3. SEO_TITLE_MISSING
            if audit.status == WebsiteAuditStatusEnum.COMPLETED.value and audit.is_reachable:
                if not audit.page_title or not audit.page_title.strip():
                    detected.append({
                        "signal_id": "SEO_TITLE_MISSING",
                        "evidence": {"page_title": audit.page_title}
                    })

            # 4. WEBSITE_UNREACHABLE
            if not audit.is_reachable:
                detected.append({
                    "signal_id": "WEBSITE_UNREACHABLE",
                    "evidence": {
                        "is_reachable": False,
                        "error_category": audit.error_category,
                        "http_status": audit.http_status
                    }
                })

            # 5. SLOW_RESPONSE
            if audit.status == WebsiteAuditStatusEnum.COMPLETED.value and audit.is_reachable:
                if audit.response_time_ms is not None and audit.response_time_ms > settings.SLOW_RESPONSE_THRESHOLD_MS:
                    detected.append({
                        "signal_id": "SLOW_RESPONSE",
                        "evidence": {
                            "response_time_ms": audit.response_time_ms,
                            "threshold_ms": settings.SLOW_RESPONSE_THRESHOLD_MS
                        }
                    })

            saved_opportunities = []
            for item in detected:
                signal_id = item["signal_id"]
                existing = db.query(DetectedOpportunity).filter(
                    DetectedOpportunity.audit_id == audit.id,
                    DetectedOpportunity.signal_id == signal_id
                ).first()

                if not existing:
                    opp = DetectedOpportunity(
                        lead_id=audit.lead_id,
                        audit_id=audit.id,
                        signal_id=signal_id,
                        evidence=item["evidence"],
                        algorithm_version=self.ALGORITHM_VERSION
                    )
                    db.add(opp)
                    saved_opportunities.append(opp)
                else:
                    saved_opportunities.append(existing)

            # Atomic commit for Transaction B
            db.commit()
            for opp in saved_opportunities:
                db.refresh(opp)

            return saved_opportunities

        except Exception as e:
            db.rollback()
            logger.error("Signal detection failed for audit %d: %s", audit_id, str(e))
            raise
        finally:
            db.close()

intelligence_service = IntelligenceService()
