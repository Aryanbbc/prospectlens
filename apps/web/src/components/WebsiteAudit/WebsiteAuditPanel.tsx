"use client";

import { useState, useEffect } from 'react';
import { WebsiteAuditResult } from '@/types/website-audit';
import { runWebsiteAudit, getWebsiteAudits } from '@/services/api';
import { useAuth } from '@clerk/nextjs';
import { AuditHistory } from './AuditHistory';
import { AuditResultView } from './AuditResultView';

interface Props {
  leadId: number;
  businessName: string;
  hasWebsite: boolean;
  websiteStatus: string;
  onAuditComplete?: () => void;
}

export const WebsiteAuditPanel = ({ leadId, businessName, hasWebsite, websiteStatus, onAuditComplete }: Props) => {
  const [audits, setAudits] = useState<WebsiteAuditResult[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isAuditing, setIsAuditing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedAudit, setSelectedAudit] = useState<WebsiteAuditResult | null>(null);

  const { isLoaded, isSignedIn } = useAuth();

  useEffect(() => {
    if (!isLoaded || !isSignedIn) return;
    let isMounted = true;

    async function runLoad() {
      setIsLoading(true);
      try {
        const data = await getWebsiteAudits(leadId);
        if (isMounted) {
          setAudits(data);
          setIsLoading(false);
        }
      } catch (err) {
        if (isMounted) {
          console.error(err);
          setError('Failed to load audit history.');
          setIsLoading(false);
        }
      }
    }

    runLoad();
    return () => { isMounted = false; };
  }, [leadId, isLoaded, isSignedIn]);

  async function handleRunAudit() {
    setIsAuditing(true);
    setError(null);
    try {
      const newAudit = await runWebsiteAudit(leadId);
      setAudits([newAudit, ...audits]);
      setSelectedAudit(newAudit);
      // Scoring runs automatically server-side; let the parent refresh
      // so the lead card shows the new score without a page reload.
      onAuditComplete?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to run audit.');
    } finally {
      setIsAuditing(false);
    }
  }

  if (isLoading) return <div className="text-mist text-sm p-4">Loading audits...</div>;

  return (
    <div className="space-y-4">
      <div className="flex justify-between items-center">
        <h3 className="text-lg font-semibold text-bone">Website Intelligence: {businessName}</h3>
        {hasWebsite && (
          <button
            onClick={handleRunAudit}
            disabled={isAuditing}
            className="px-3 py-1.5 bg-bone hover:bg-bone-dim text-abyss text-xs font-medium rounded transition disabled:opacity-50"
          >
            {isAuditing ? 'Auditing...' : 'Run New Audit'}
          </button>
        )}
      </div>

      {!hasWebsite && (
        <div className="p-4 bg-abyss border border-line rounded text-sm text-fog">
          {websiteStatus === 'No website listed'
            ? 'No website is recorded in OpenStreetMap.'
            : 'Website availability is unverified.'}
        </div>
      )}

      {error && <div className="text-red-400 text-sm p-2 bg-red-950/20 rounded">{error}</div>}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <AuditHistory
          audits={audits}
          onSelect={setSelectedAudit}
          selectedAuditId={selectedAudit?.id}
        />
        {selectedAudit && <AuditResultView audit={selectedAudit} />}
      </div>
    </div>
  );
};
