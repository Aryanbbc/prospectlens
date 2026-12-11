import { Business } from '../types/business';
import { Lead } from '../types/lead';
import { WebsiteAuditResult } from '../types/website-audit';
import { InsightsResponse } from '../types/intelligence';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000';

export async function searchBusinesses(
  city: string,
  category: string,
  limit: number = 50
): Promise<Business[]> {
  const params = new URLSearchParams({
    city,
    category,
    limit: limit.toString(),
  });

  const response = await fetch(`${API_BASE_URL}/api/v1/discovery/search?${params}`);

  if (!response.ok) {
    throw new Error(`Failed to fetch businesses: ${response.statusText}`);
  }

  return response.json();
}

export async function saveLead(leadData: Record<string, unknown>): Promise<Lead> {
  const response = await fetch(`${API_BASE_URL}/api/v1/leads`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(leadData),
  });

  if (response.status === 409) {
    throw new Error('This business is already saved as a lead.');
  }

  if (!response.ok) {
    throw new Error('Failed to save lead.');
  }

  return response.json();
}

export async function getLeads(options?: {
  status?: string;
  sortByScore?: boolean;
  order?: 'asc' | 'desc';
}): Promise<Lead[]> {
  const params = new URLSearchParams();
  if (options?.status) params.set('status', options.status);
  if (options?.sortByScore) {
    params.set('sort_by', 'score');
    params.set('order', options.order ?? 'desc');
  }
  const qs = params.toString();
  const url = qs ? `${API_BASE_URL}/api/v1/leads?${qs}` : `${API_BASE_URL}/api/v1/leads`;
  const response = await fetch(url);

  if (!response.ok) {
    throw new Error('Failed to fetch leads.');
  }

  return response.json();
}

export async function updateLead(leadId: number, data: Record<string, unknown>): Promise<Lead> {
  const response = await fetch(`${API_BASE_URL}/api/v1/leads/${leadId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error('Failed to update lead.');
  }

  return response.json();
}

export async function deleteLead(leadId: number): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/api/v1/leads/${leadId}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    throw new Error('Failed to delete lead.');
  }
}

export async function runWebsiteAudit(leadId: number): Promise<WebsiteAuditResult> {
  const response = await fetch(`${API_BASE_URL}/api/v1/leads/${leadId}/website-audits`, {
    method: 'POST',
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => ({}));
    throw new Error(errorData.detail || 'Failed to run website audit.');
  }

  return response.json();
}

export async function getWebsiteAudits(leadId: number): Promise<WebsiteAuditResult[]> {
  const response = await fetch(`${API_BASE_URL}/api/v1/leads/${leadId}/website-audits`);

  if (!response.ok) {
    throw new Error('Failed to fetch website audits.');
  }

  return response.json();
}

export async function getWebsiteAudit(auditId: number): Promise<WebsiteAuditResult> {
  const response = await fetch(`${API_BASE_URL}/api/v1/website-audits/${auditId}`);

  if (!response.ok) {
    throw new Error('Failed to fetch website audit.');
  }

  return response.json();
}

export async function getInsights(limit: number = 10): Promise<InsightsResponse> {
  const response = await fetch(`${API_BASE_URL}/api/v1/intelligence/insights?limit=${limit}`);

  if (!response.ok) {
    throw new Error('Failed to fetch intelligence insights.');
  }

  return response.json();
}
