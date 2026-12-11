/** Phase 7.4 M3a backend contract — mirrors app/schemas/intelligence.py. */

export interface InsightsSummary {
  total_leads: number;
  scored_leads: number;
  critical_leads: number;
  critical_findings: number;
  stale_audit_leads: number;
  unknown_audit_age_leads: number;
}

export interface CriticalFinding {
  lead_id: number;
  business_name: string;
  business_city: string;
  audit_id: number;
  audit_status: string;
  audit_created_at: string | null;
  signal_id: string;
  title: string | null;
  explanation: string | null;
  severity: string;
  category: string;
  metadata_source: string;
  evidence: Record<string, unknown> | null;
  detected_at: string | null;
}

export interface HighPriorityLead {
  lead_id: number;
  business_name: string;
  business_city: string;
  opportunity_score: number;
  score_status: string;
  snapshot_id: number;
  algorithm_version: string;
  snapshot_created_at: string;
  source_audit_id: number | null;
  source_audit_created_at: string | null;
  source_audit_status: string | null;
}

export interface LatestAuditEntry {
  lead_id: number;
  business_name: string;
  business_city: string;
  audit_id: number;
  audit_status: string;
  audit_created_at: string | null;
  audit_age_days: number | null;
  age_classification: string;
  latest_score: number | null;
  latest_score_status: string | null;
  latest_snapshot_id: number | null;
  latest_algorithm_version: string | null;
  latest_snapshot_created_at: string | null;
}

export interface StaleAudit extends Omit<LatestAuditEntry, 'age_classification'> {
  age_classification: 'stale';
}

export interface UnknownAgeAudit extends Omit<LatestAuditEntry, 'age_classification'> {
  age_classification: 'unknown';
}

export interface CategoryInsight {
  category: string;
  signal_id: string;
  title: string | null;
  severity: string;
  affected_leads: number;
  finding_count: number;
}

export interface InsightsResponse {
  generated_at: string;
  summary: InsightsSummary;
  critical_findings: CriticalFinding[];
  high_priority_leads: HighPriorityLead[];
  stale_audits: StaleAudit[];
  unknown_age_audits: UnknownAgeAudit[];
  category_breakdown: CategoryInsight[];
}
