from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON, Float, UniqueConstraint
from datetime import datetime, timezone
from app.core.database import Base
from sqlalchemy.orm import relationship

class SignalDefinition(Base):
    __tablename__ = "signal_definitions"

    id = Column(Integer, primary_key=True, index=True)
    signal_id = Column(String, unique=True, nullable=False, index=True)
    category = Column(String, nullable=False)
    title = Column(String, nullable=False)
    explanation = Column(Text, nullable=False)
    severity = Column(String, nullable=False) # 'critical', 'high', 'medium', 'low'

class DetectedOpportunity(Base):
    __tablename__ = "detected_opportunities"

    id = Column(Integer, primary_key=True, index=True)
    lead_id = Column(Integer, ForeignKey("leads.id"), nullable=False, index=True)
    audit_id = Column(Integer, ForeignKey("website_audits.id"), nullable=False, index=True)
    signal_id = Column(String, ForeignKey("signal_definitions.signal_id"), nullable=False, index=True)

    evidence = Column(JSON, nullable=True)
    detected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    algorithm_version = Column(String, nullable=False, default="1.0.0")

    lead = relationship("LeadModel")
    audit = relationship("WebsiteAuditModel")
    definition = relationship("SignalDefinition", foreign_keys=[signal_id], primaryjoin="SignalDefinition.signal_id == DetectedOpportunity.signal_id")

    __table_args__ = (
        UniqueConstraint('audit_id', 'signal_id', name='_audit_signal_uc'),
    )
