import { WebsiteAuditResult } from '@/types/website-audit';

interface Props {
  audits: WebsiteAuditResult[];
  onSelect: (audit: WebsiteAuditResult) => void;
  selectedAuditId?: number;
}

export const AuditHistory = ({ audits, onSelect, selectedAuditId }: Props) => {
  if (audits.length === 0) {
    return <div className="p-4 bg-panel border border-line rounded text-sm text-mist">No audits recorded.</div>;
  }

  return (
    <div className="border border-line rounded bg-panel overflow-hidden">
      <div className="p-3 border-b border-line font-medium text-xs text-fog uppercase tracking-wider">Audit History</div>
      <div className="max-h-64 overflow-y-auto">
        {audits.map((audit) => (
          <button
            key={audit.id}
            onClick={() => onSelect(audit)}
            className={`w-full p-3 text-left border-b border-line text-xs transition ${
              selectedAuditId === audit.id ? 'bg-line' : 'hover:bg-line/50'
            }`}
          >
            <div className="flex justify-between">
              <span className="text-bone-dim">{new Date(audit.created_at).toLocaleString()}</span>
              <span className={`capitalize ${audit.status === 'completed' ? 'text-green-500' : 'text-red-500'}`}>
                {audit.status}
              </span>
            </div>
            <div className="text-mist mt-1">
              {audit.is_reachable ? `${audit.http_status} • ${audit.response_time_ms != null ? `${Math.round(audit.response_time_ms)}ms` : '—'}` : 'Not reachable'}
            </div>
          </button>
        ))}
      </div>
    </div>
  );
};
