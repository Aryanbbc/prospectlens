import { WebsiteAuditResult } from '@/types/website-audit';

interface Props {
  audits: WebsiteAuditResult[];
  onSelect: (audit: WebsiteAuditResult) => void;
  selectedAuditId?: number;
}

export const AuditHistory = ({ audits, onSelect, selectedAuditId }: Props) => {
  if (audits.length === 0) {
    return <div className="p-4 bg-zinc-900 border border-zinc-800 rounded text-sm text-zinc-500">No audits recorded.</div>;
  }

  return (
    <div className="border border-zinc-800 rounded bg-zinc-900 overflow-hidden">
      <div className="p-3 border-b border-zinc-800 font-medium text-xs text-zinc-400 uppercase tracking-wider">Audit History</div>
      <div className="max-h-64 overflow-y-auto">
        {audits.map((audit) => (
          <button
            key={audit.id}
            onClick={() => onSelect(audit)}
            className={`w-full p-3 text-left border-b border-zinc-800 text-xs transition ${
              selectedAuditId === audit.id ? 'bg-zinc-800' : 'hover:bg-zinc-800/50'
            }`}
          >
            <div className="flex justify-between">
              <span className="text-zinc-300">{new Date(audit.created_at).toLocaleString()}</span>
              <span className={`capitalize ${audit.status === 'completed' ? 'text-green-500' : 'text-red-500'}`}>
                {audit.status}
              </span>
            </div>
            <div className="text-zinc-500 mt-1">
              {audit.is_reachable ? `${audit.http_status} • ${audit.response_time_ms}ms` : 'Not reachable'}
            </div>
          </button>
        ))}
      </div>
    </div>
  );
};
