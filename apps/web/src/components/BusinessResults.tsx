import { Business } from '@/types/business';
import { BusinessCard } from './BusinessCard';

export const BusinessResults = ({ businesses }: { businesses: Business[] }) => {
  if (businesses.length === 0) {
    return (
      <div className="text-center py-12 border border-dashed border-zinc-800 rounded-lg">
        <p className="text-zinc-500">No businesses found matching criteria.</p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
      {businesses.map((business, index) => (
        <BusinessCard key={business.osm_id || index} business={business} />
      ))}
    </div>
  );
};
