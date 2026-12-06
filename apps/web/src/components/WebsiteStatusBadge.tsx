import { Business } from '@/types/business';

export const WebsiteStatusBadge = ({ status }: { status: Business['website_status'] }) => {
  const styles = {
    'Website listed': 'bg-green-500/10 text-green-500 border-green-500/20',
    'No website listed': 'bg-amber-500/10 text-amber-500 border-amber-500/20',
    'Unknown': 'bg-zinc-500/10 text-zinc-500 border-zinc-500/20',
  };

  return (
    <span className={`px-2 py-0.5 rounded-full text-xs border ${styles[status]}`}>
      {status}
    </span>
  );
};
