import { Business } from '../types/business';
import { Lead } from '../types/lead';
import { WebsiteAuditResult } from '../types/website-audit';
import { InsightsResponse } from '../types/intelligence';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8000';

/**
 * Thrown when a protected API call is attempted without a Clerk session
 * (signed out, or auth still loading). Callers can branch on this to send
 * the user to sign-in instead of flashing a generic backend error.
 */
export class AuthRequiredError extends Error {
  constructor(message = 'Authentication required') {
    super(message);
    this.name = 'AuthRequiredError';
  }
}

type TokenGetter = () => Promise<string | null>;

let tokenGetter: TokenGetter | null = null;

/**
 * Registered once by <ClerkAuthBridge> (inside ClerkProvider) with a getter
 * backed by Clerk's useAuth().getToken() — fresh ~60s session JWTs, refreshed
 * by Clerk transparently. This module stays hook-free; no React auth state
 * lives here, and user identity is never derived client-side.
 */
export function setTokenGetter(getter: TokenGetter | null): void {
  tokenGetter = getter;
}

async function authedFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const token = tokenGetter ? await tokenGetter() : null;
  if (!token) {
    throw new AuthRequiredError();
  }
  const headers = new Headers(init.headers);
  headers.set('Authorization', `Bearer ${token}`);
  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  if (response.status === 401) {
    throw new AuthRequiredError('Your session has expired. Please sign in again.');
  }
  return response;
}

async function errorDetail(response: Response): Promise<string | null> {
  try {
    const data = await response.json();
    return typeof data?.detail === 'string' && data.detail ? data.detail : null;
  } catch {
    return null;
  }
}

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

  const response = await authedFetch(`/api/v1/discovery/search?${params}`);

  if (!response.ok) {
    throw new Error((await errorDetail(response)) ?? 'Failed to fetch businesses.');
  }

  return response.json();
}

export async function saveLead(leadData: Record<string, unknown>): Promise<Lead> {
  const response = await authedFetch('/api/v1/leads', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(leadData),
  });

  if (response.status === 409) {
    throw new Error('This business is already saved as a lead.');
  }

  if (!response.ok) {
    throw new Error((await errorDetail(response)) ?? 'Failed to save lead.');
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
  const url = qs ? `/api/v1/leads?${qs}` : '/api/v1/leads';
  const response = await authedFetch(url);

  if (!response.ok) {
    throw new Error((await errorDetail(response)) ?? 'Failed to fetch leads.');
  }

  return response.json();
}

export async function updateLead(leadId: number, data: Record<string, unknown>): Promise<Lead> {
  const response = await authedFetch(`/api/v1/leads/${leadId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error((await errorDetail(response)) ?? 'Failed to update lead.');
  }

  return response.json();
}

export async function deleteLead(leadId: number): Promise<void> {
  const response = await authedFetch(`/api/v1/leads/${leadId}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    throw new Error((await errorDetail(response)) ?? 'Failed to delete lead.');
  }
}

export async function runWebsiteAudit(leadId: number): Promise<WebsiteAuditResult> {
  const response = await authedFetch(`/api/v1/leads/${leadId}/website-audits`, {
    method: 'POST',
  });

  if (!response.ok) {
    throw new Error((await errorDetail(response)) ?? 'Failed to run website audit.');
  }

  return response.json();
}

export async function getWebsiteAudits(leadId: number): Promise<WebsiteAuditResult[]> {
  const response = await authedFetch(`/api/v1/leads/${leadId}/website-audits`);

  if (!response.ok) {
    throw new Error((await errorDetail(response)) ?? 'Failed to fetch website audits.');
  }

  return response.json();
}

export async function getWebsiteAudit(auditId: number): Promise<WebsiteAuditResult> {
  const response = await authedFetch(`/api/v1/website-audits/${auditId}`);

  if (!response.ok) {
    throw new Error((await errorDetail(response)) ?? 'Failed to fetch website audit.');
  }

  return response.json();
}

export async function getInsights(limit: number = 10): Promise<InsightsResponse> {
  const response = await authedFetch(`/api/v1/intelligence/insights?limit=${limit}`);

  if (!response.ok) {
    throw new Error((await errorDetail(response)) ?? 'Failed to fetch intelligence insights.');
  }

  return response.json();
}
