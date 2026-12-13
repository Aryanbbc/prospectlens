from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text, Boolean, Index
from datetime import datetime, timezone
import enum
from app.core.database import Base
from sqlalchemy.orm import relationship

class WebsiteAuditStatusEnum(str, enum.Enum):
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"

class WebsiteAuditModel(Base):
    __tablename__ = "website_audits"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE", name="fk_website_audits_lead_id"), nullable=False, index=True)
    requested_url = Column(String, nullable=False)

    # Audit Status
    status = Column(String, default=WebsiteAuditStatusEnum.COMPLETED.value, index=True, nullable=False)
    error_category = Column(String, nullable=True) # E.g., 'network', 'invalid_url', 'ssrf_blocked'

    # Metrics
    http_status = Column(Integer, nullable=True)
    is_reachable = Column(Boolean, default=False)
    response_time_ms = Column(Float, nullable=True)
    response_size_bytes = Column(Integer, nullable=True)
    content_type = Column(String, nullable=True)

    # HTTPS/TLS
    is_https = Column(Boolean, default=False)
    tls_verification_status = Column(Boolean, nullable=True)

    # SEO / Content
    page_title = Column(String, nullable=True)
    meta_description = Column(Text, nullable=True)
    has_viewport_tag = Column(Boolean, default=False)
    tel_link_count = Column(Integer, default=0)
    mailto_link_count = Column(Integer, default=0)
    image_count = Column(Integer, default=0)
    images_with_alt_count = Column(Integer, default=0)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=True)

    lead = relationship("LeadModel")

    __table_args__ = (
        # Accelerates latest-audit-per-lead selection (insights dashboard):
        # filter by lead_id, order by created_at DESC (NULLS LAST), id DESC.
        Index('ix_website_audits_lead_created_id', 'lead_id', 'created_at', 'id'),
    )
