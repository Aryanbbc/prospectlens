import { Business } from './business';

export type LeadStatus = 'new' | 'contacted' | 'interested' | 'converted' | 'not_interested';

export interface Lead {
  id: number;
  status: LeadStatus;
  notes?: string;
  follow_up_date?: string;
  created_at: string;
  updated_at: string;
  business: Business;
  /** Latest snapshot score (0–100 observed improvement opportunities); null when unscored. */
  opportunity_score?: number | null;
  score_snapshot_id?: number | null;
  score_algorithm_version?: string | null;
}
