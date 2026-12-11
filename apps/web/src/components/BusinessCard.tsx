"use client";

import { useState } from "react";
import { Business } from "@/types/business";
import { WebsiteStatusBadge } from "./WebsiteStatusBadge";
import { saveLead } from "@/services/api";

export const BusinessCard = ({ business }: { business: Business }) => {
  const [isSaving, setIsSaving] = useState(false);
  const [isSaved, setIsSaved] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSaveLead = async () => {
    setIsSaving(true);
    setErrorMsg(null);
    try {
      await saveLead({ business, status: "new" });
      setIsSaved(true);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Failed to save";
      if (message.includes("already saved")) {
        setIsSaved(true);
        setErrorMsg("Already saved");
      } else {
        setErrorMsg(message);
      }
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <article className="pl-surface pl-surface-hover flex flex-col justify-between rounded-[2px] p-5">
      <div>
        <div className="mb-3 flex items-start justify-between gap-3">
          <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-mist">
            {business.category}
          </p>
          <WebsiteStatusBadge status={business.website_status} />
        </div>
        <h3 className="text-[17px] font-semibold leading-snug tracking-tight text-bone">
          {business.name}
        </h3>
        <p className="mt-1.5 text-[13px] leading-relaxed text-fog">
          {business.address || "Address not specified"}, {business.city}
        </p>

        <div className="mt-4 space-y-2 border-t border-line-soft pt-4 text-[13px]">
          {business.phone && (
            <p className="text-bone-dim">
              <span className="mr-2 font-mono text-[9px] uppercase tracking-[0.2em] text-mist">Tel</span>
              {business.phone}
            </p>
          )}
          {business.website ? (
            <p className="truncate">
              <span className="mr-2 font-mono text-[9px] uppercase tracking-[0.2em] text-mist">Web</span>
              <a
                href={business.website}
                target="_blank"
                rel="noopener noreferrer"
                className="text-bone underline decoration-line-strong underline-offset-4 transition-colors hover:decoration-bone"
              >
                {business.website}
              </a>
            </p>
          ) : (
            <p className="text-mist">
              <span className="mr-2 font-mono text-[9px] uppercase tracking-[0.2em]">Web</span>
              No website linked
            </p>
          )}
        </div>
      </div>

      <div className="mt-6 flex items-center justify-between border-t border-line-soft pt-4">
        <span className="font-mono text-[10px] tracking-wider text-mist">ID {business.osm_id}</span>
        <button
          onClick={handleSaveLead}
          disabled={isSaving || isSaved}
          className={isSaved ? "pl-btn-ghost !border-bone/40 !text-bone" : "pl-btn-ghost !py-2 text-xs"}
        >
          {isSaving ? "Saving…" : isSaved ? "✓ Saved" : "Save as lead"}
        </button>
      </div>
      {errorMsg && errorMsg !== "Already saved" && (
        <p className="mt-2 text-[11px] text-red-400" role="alert">{errorMsg}</p>
      )}
    </article>
  );
};
