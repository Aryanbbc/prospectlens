from sqlalchemy.orm import Session
from typing import Dict, Any, List, Optional
import logging
from app.models.website_audit import WebsiteAuditModel, WebsiteAuditStatusEnum
from app.models.lead import LeadModel
from app.providers.website import fetch_and_audit_url
from app.schemas.website_audit import WebsiteAuditResult

logger = logging.getLogger(__name__)

class WebsiteAuditService:
    async def run_audit(self, db: Session, lead_id: int, user_id: str) -> WebsiteAuditModel:
        # 1. Validate lead ownership and website (cross-user id -> not found)
        lead = (
            db.query(LeadModel)
            .join(LeadModel.business)
            .filter(LeadModel.id == lead_id, LeadModel.user_id == user_id)
            .first()
        )
        if not lead:
            raise ValueError("Lead not found.")

        url = lead.business.website
        if not url:
            raise ValueError("No website listed for this business.")

        # 2. Perform audit
        audit_results = await fetch_and_audit_url(url)

        # 3. Store result
        audit_model = WebsiteAuditModel(
            lead_id=lead_id,
            requested_url=url,
            status=WebsiteAuditStatusEnum(audit_results.get("status", "failed")),
            error_category=audit_results.get("error_category"),
            http_status=audit_results.get("http_status"),
            is_reachable=audit_results.get("is_reachable", False),
            response_time_ms=audit_results.get("response_time_ms"),
            response_size_bytes=audit_results.get("response_size_bytes"),
            content_type=audit_results.get("content_type"),
            is_https=audit_results.get("is_https", False),
            tls_verification_status=audit_results.get("tls_verification_status"),
            page_title=audit_results.get("page_title"),
            meta_description=audit_results.get("meta_description"),
            has_viewport_tag=audit_results.get("has_viewport_tag", False),
            tel_link_count=audit_results.get("tel_link_count", 0),
            mailto_link_count=audit_results.get("mailto_link_count", 0),
            image_count=audit_results.get("image_count", 0),
            images_with_alt_count=audit_results.get("images_with_alt_count", 0),
        )

        db.add(audit_model)
        db.commit()
        db.refresh(audit_model)

        # 4. Trigger signal detection (Transaction B, own session inside
        # the intelligence service), then automatic scoring (Transaction C,
        # own sessions inside the scoring service). The audit above is
        # already committed, so neither failure can lose it; scoring
        # failures are logged with lead/audit context and never fail the
        # audit response. Scoring targets this exact audit_id so a
        # concurrent newer audit cannot redirect the calculation.
        try:
            from app.services.intelligence import intelligence_service
            intelligence_service.detect_opportunities_for_audit(audit_model.id)
        except Exception as e:
            # Audit is already committed, log detection error but don't fail audit workflow
            logger.error("Failed to generate opportunity signals for audit %d: %s", audit_model.id, str(e))
        else:
            try:
                from app.services.scoring import ScoringService
                ScoringService.score_lead(lead_id, audit_id=audit_model.id)
            except Exception as e:
                logger.error(
                    "Failed to score lead %d for audit %d: %s",
                    lead_id, audit_model.id, str(e),
                )

        return audit_model

    def get_lead_audits(self, db: Session, lead_id: int, user_id: str) -> List[WebsiteAuditModel]:
        lead = db.query(LeadModel).filter(
            LeadModel.id == lead_id, LeadModel.user_id == user_id
        ).first()
        if not lead:
            raise ValueError("Lead not found.")
        return db.query(WebsiteAuditModel).filter(WebsiteAuditModel.lead_id == lead_id).order_by(WebsiteAuditModel.created_at.desc()).all()

    def get_audit(self, db: Session, audit_id: int, user_id: str) -> WebsiteAuditModel:
        # Never by audit_id alone: join through the parent lead and verify
        # ownership, so a guessed audit id from another user reads as 404.
        audit = (
            db.query(WebsiteAuditModel)
            .join(LeadModel, WebsiteAuditModel.lead_id == LeadModel.id)
            .filter(
                WebsiteAuditModel.id == audit_id,
                LeadModel.user_id == user_id,
            )
            .first()
        )
        if not audit:
            raise ValueError("Audit not found.")
        return audit

website_audit_service = WebsiteAuditService()
