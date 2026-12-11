import { Business } from "@/types/business";
import { BusinessCard } from "./BusinessCard";

export const BusinessResults = ({ businesses }: { businesses: Business[] }) => {
  if (businesses.length === 0) {
    return (
      <div className="border border-dashed border-line-strong px-6 py-14 text-center">
        <p className="pl-eyebrow">No signal</p>
        <p className="mt-2 text-sm text-fog">No businesses found matching criteria.</p>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
      {businesses.map((business, index) => (
        <BusinessCard key={business.osm_id || index} business={business} />
      ))}
    </div>
  );
};
