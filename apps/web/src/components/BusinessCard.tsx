import { Business } from '@/types/business';
import { WebsiteStatusBadge } from './WebsiteStatusBadge';

export const BusinessCard = ({ business }: { business: Business }) => {
  return (
    <div className="border border-zinc-800 bg-zinc-900 rounded-lg p-4 hover:border-zinc-700 transition-colors">
      <div className="flex justify-between items-start mb-2">
        <h3 className="text-lg font-semibold text-zinc-100">{business.name}</h3>
        <WebsiteStatusBadge status={business.website_status} />
      </div>
      <p className="text-sm text-zinc-400 capitalize mb-1">{business.category}</p>
      <p className="text-sm text-zinc-400 text-xs">{business.address}, {business.city}</p>
      
      <div className="mt-4 pt-4 border-t border-zinc-800 flex flex-col gap-2">
        {business.phone && (
          <p className="text-sm text-zinc-300">📞 {business.phone}</p>
        )}
        {business.website ? (
          <a href={business.website} target="_blank" rel="noopener noreferrer" className="text-sm text-blue-400 hover:underline">
            🌐 {business.website}
          </a>
        ) : (
          <p className="text-sm text-zinc-500">🌐 No website linked</p>
        )}
      </div>
      <p className="text-[10px] text-zinc-600 mt-4">Source: {business.source} | ID: {business.osm_id}</p>
    </div>
  );
};
