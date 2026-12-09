"use client";

import { useState } from 'react';
import { Business } from '@/types/business';
import { WebsiteStatusBadge } from './WebsiteStatusBadge';
import { saveLead } from '@/services/api';

export const BusinessCard = ({ business }: { business: Business }) => {
  const [isSaving, setIsSaving] = useState(false);
  const [isSaved, setIsSaved] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSaveLead = async () => {
    setIsSaving(true);
    setErrorMsg(null);
    try {
      await saveLead({ business, status: 'new' });
      setIsSaved(true);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Failed to save';
      if (message.includes('already saved')) {
        setIsSaved(true);
        setErrorMsg('Already saved');
      } else {
        setErrorMsg(message);
      }
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="border border-zinc-800 bg-zinc-900 rounded-lg p-4 hover:border-zinc-700 transition-colors flex flex-col justify-between">
      <div>
        <div className="flex justify-between items-start mb-2">
          <h3 className="text-lg font-semibold text-zinc-100">{business.name}</h3>
          <WebsiteStatusBadge status={business.website_status} />
        </div>
        <p className="text-sm text-zinc-400 capitalize mb-1">{business.category}</p>
        <p className="text-sm text-zinc-400 text-xs">{business.address || 'Address not specified'}, {business.city}</p>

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
      </div>

      <div className="mt-6 pt-4 border-t border-zinc-800 flex items-center justify-between">
        <span className="text-[10px] text-zinc-600">ID: {business.osm_id}</span>
        <button
          onClick={handleSaveLead}
          disabled={isSaving || isSaved}
          className={`px-3 py-1.5 rounded text-xs font-medium transition ${
            isSaved
              ? 'bg-emerald-950/40 text-emerald-400 border border-emerald-800/60 cursor-default'
              : 'bg-zinc-800 hover:bg-zinc-700 text-zinc-200 border border-zinc-700'
          }`}
        >
          {isSaving ? 'Saving...' : isSaved ? '✓ Saved' : 'Save as Lead'}
        </button>
      </div>
      {errorMsg && errorMsg !== 'Already saved' && (
        <p className="text-[10px] text-red-400 mt-2">{errorMsg}</p>
      )}
    </div>
  );
};
