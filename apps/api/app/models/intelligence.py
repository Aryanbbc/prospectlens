from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON, Float, UniqueConstraint, Index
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
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE", name="fk_detected_opportunities_lead_id"), nullable=False, index=True)
    audit_id = Column(Integer, ForeignKey("website_audits.id", ondelete="CASCADE", name="fk_detected_opportunities_audit_id"), nullable=False, index=True)
    signal_id = Column(String, ForeignKey("signal_definitions.signal_id", name="fk_detected_opportunities_signal_id"), nullable=False, index=True)
    evidence = Column(JSON, nullable=True)
    detected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    algorithm_version = Column(String, nullable=False, default="1.0.0")

    lead = relationship("LeadModel")
    audit = relationship("WebsiteAuditModel")
    definition = relationship("SignalDefinition", foreign_keys=[signal_id], primaryjoin="SignalDefinition.signal_id == DetectedOpportunity.signal_id")

    __table_args__ = (
        UniqueConstraint('audit_id', 'signal_id', name='_audit_signal_uc'),
    )

class LeadScoreSnapshot(Base):
    __tablename__ = "lead_score_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    # Snapshots die with their lead (CASCADE), but survive a standalone
    # audit deletion (SET NULL) so historical score history is preserved
    # whenever the audit row alone is removed.
    lead_id = Column(Integer, ForeignKey("leads.id", ondelete="CASCADE", name="fk_lead_score_snapshots_lead_id"), nullable=False, index=True)
    audit_id = Column(Integer, ForeignKey("website_audits.id", ondelete="SET NULL", name="fk_lead_score_snapshots_audit_id"), nullable=True, index=True)
    score = Column(Integer, nullable=True)
    status = Column(String, nullable=False) # "complete", "partial", "stale", "unavailable"
    algorithm_version = Column(String, nullable=False, default="1.0.0")
    breakdown = Column(JSON, nullable=False)
    config_snapshot = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    lead = relationship("LeadModel")
    audit = relationship("WebsiteAuditModel")

    __table_args__ = (
        UniqueConstraint('audit_id', 'algorithm_version', name='_audit_algo_uc'),
        # Accelerates latest-snapshot-per-lead selection in lead listing:
        # filter by lead_id, order by created_at DESC, id DESC.
        Index('ix_lead_score_snapshots_lead_created_id', 'lead_id', 'created_at', 'id'),
    )
