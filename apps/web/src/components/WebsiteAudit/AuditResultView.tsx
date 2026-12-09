import { WebsiteAuditResult } from '@/types/website-audit';

interface Props {
  audit: WebsiteAuditResult;
}

export const AuditResultView = ({ audit }: Props) => {
  return (
    <div className="border border-zinc-800 rounded bg-zinc-900 p-4 space-y-4">
      <div className="text-sm font-medium text-zinc-100">Audit Details ({new Date(audit.created_at).toLocaleString()})</div>

      <div className="grid grid-cols-2 gap-4 text-xs">
        <div>
          <p className="text-zinc-500">Status</p>
          <p className="text-zinc-200 capitalize">{audit.status}</p>
        </div>
        <div>
          <p className="text-zinc-500">HTTP Status</p>
          <p className="text-zinc-200">{audit.http_status ?? 'N/A'}</p>
        </div>
        <div>
          <p className="text-zinc-500">Reachability</p>
          <p className={audit.is_reachable ? 'text-green-500' : 'text-red-500'}>
            {audit.is_reachable ? 'Reachable' : 'Not Reachable'}
          </p>
        </div>
        <div>
          <p className="text-zinc-500">Response Time</p>
          <p className="text-zinc-200">{audit.response_time_ms ? `${audit.response_time_ms}ms` : 'N/A'}</p>
        </div>
        <div>
          <p className="text-zinc-500">HTTPS</p>
          <p className={audit.is_https ? 'text-green-500' : 'text-red-500'}>
            {audit.is_https ? 'Yes' : 'No'}
          </p>
        </div>
        <div>
          <p className="text-zinc-500">Response Size</p>
          <p className="text-zinc-200">{audit.response_size_bytes ? `${Math.round(audit.response_size_bytes / 1024)} KB` : 'N/A'}</p>
        </div>
      </div>

      <div className="pt-4 border-t border-zinc-800 space-y-2">
        <p className="text-zinc-500 text-xs">SEO & Content</p>
        <p className="text-zinc-200 text-xs italic">Title: {audit.page_title || 'N/A'}</p>
        <p className="text-zinc-200 text-xs truncate">Meta: {audit.meta_description || 'N/A'}</p>
        <p className="text-zinc-200 text-xs">Viewport: {audit.has_viewport_tag ? 'Yes' : 'No'}</p>
      </div>

      <div className="pt-4 border-t border-zinc-800 grid grid-cols-3 gap-2 text-center">
        <div>
          <p className="text-zinc-500 text-xs">Phones</p>
          <p className="text-zinc-200 text-lg">{audit.tel_link_count}</p>
        </div>
        <div>
          <p className="text-zinc-500 text-xs">Emails</p>
          <p className="text-zinc-200 text-lg">{audit.mailto_link_count}</p>
        </div>
        <div>
          <p className="text-zinc-500 text-xs">Images</p>
          <p className="text-zinc-200 text-lg">{audit.image_count}</p>
        </div>
      </div>
    </div>
  );
};
