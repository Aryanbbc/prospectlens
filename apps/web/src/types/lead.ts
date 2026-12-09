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
}
