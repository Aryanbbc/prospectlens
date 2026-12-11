from pydantic import BaseModel, ConfigDict
from typing import Dict, List, Any, Optional
from datetime import datetime

class LeadScoreResponse(BaseModel):
    lead_id: int
    score: Optional[int] = None
    status: str
    algorithm_version: str
    snapshot_id: int
    source_audit_id: Optional[int] = None
    created_at: datetime
    signals_considered: List[Dict[str, Any]]
    signals_excluded: List[Dict[str, Any]]
    category_totals: Dict[str, Any]
    calculation: Dict[str, Any]

    model_config = ConfigDict(from_attributes=True)


class InsightsSummary(BaseModel):
    total_leads: int
    scored_leads: int
    critical_leads: int
    critical_findings: int
    stale_audit_leads: int
    unknown_audit_age_leads: int


class CriticalFinding(BaseModel):
    lead_id: int
    business_name: str
    business_city: str
    audit_id: int
    audit_status: str
    audit_created_at: Optional[datetime] = None
    signal_id: str
    title: Optional[str] = None
    explanation: Optional[str] = None
    severity: str
    category: str
    metadata_source: str
    evidence: Optional[Dict[str, Any]] = None
    detected_at: Optional[datetime] = None


class HighPriorityLead(BaseModel):
    lead_id: int
    business_name: str
    business_city: str
    opportunity_score: int
    score_status: str
    snapshot_id: int
    algorithm_version: str
    snapshot_created_at: datetime
    source_audit_id: Optional[int] = None
    source_audit_created_at: Optional[datetime] = None
    source_audit_status: Optional[str] = None


class LatestAuditEntry(BaseModel):
    lead_id: int
    business_name: str
    business_city: str
    audit_id: int
    audit_status: str
    audit_created_at: Optional[datetime] = None
    audit_age_days: Optional[float] = None
    age_classification: str
    latest_score: Optional[int] = None
    latest_score_status: Optional[str] = None
    latest_snapshot_id: Optional[int] = None
    latest_algorithm_version: Optional[str] = None
    latest_snapshot_created_at: Optional[datetime] = None


class CategoryBreakdownItem(BaseModel):
    category: str
    signal_id: str
    title: Optional[str] = None
    severity: str
    affected_leads: int
    finding_count: int


class InsightsResponse(BaseModel):
    generated_at: datetime
    summary: InsightsSummary
    critical_findings: List[CriticalFinding]
    high_priority_leads: List[HighPriorityLead]
    stale_audits: List[LatestAuditEntry]
    unknown_age_audits: List[LatestAuditEntry]
    category_breakdown: List[CategoryBreakdownItem]
