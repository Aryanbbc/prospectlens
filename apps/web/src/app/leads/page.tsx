"use client";

import { useState, useEffect, useMemo } from 'react';
import { Sidebar } from '@/components/Sidebar';
import { getLeads, updateLead, deleteLead } from '@/services/api';
import { useAuth } from '@clerk/nextjs';
import { Lead, LeadStatus } from '@/types/lead';
import { WebsiteAuditPanel } from '@/components/WebsiteAudit/WebsiteAuditPanel';
import { WebsiteStatusBadge } from '@/components/WebsiteStatusBadge';

const STATUSES: { label: string; value: string }[] = [
  { label: 'All', value: 'all' },
  { label: 'New', value: 'new' },
  { label: 'Contacted', value: 'contacted' },
  { label: 'Interested', value: 'interested' },
  { label: 'Converted', value: 'converted' },
  { label: 'Not Interested', value: 'not_interested' },
];

export default function LeadsPage() {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedStatusFilter, setSelectedStatusFilter] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('asc');
  // Opportunity-score sorting is server-side and distinct from name sorting.
  const [scoreSort, setScoreSort] = useState<'none' | 'desc' | 'asc'>('none');

  // Modal / Editing state
  const [editingLead, setEditingLead] = useState<Lead | null>(null);
  const [editNotes, setEditNotes] = useState<string>('');
  const [editFollowUp, setEditFollowUp] = useState<string>('');
  const [editStatus, setEditStatus] = useState<LeadStatus>('new');
  const [isUpdating, setIsUpdating] = useState(false);

  // Delete confirmation modal state
  const [deletingLeadId, setDeletingLeadId] = useState<number | null>(null);
  // Audit panel state
  const [auditingLead, setAuditingLead] = useState<Lead | null>(null);

  const { isLoaded, isSignedIn } = useAuth();

  useEffect(() => {
    if (!isLoaded || !isSignedIn) return;
    let isMounted = true;
    async function load() {
      setIsLoading(true);
      setError(null);
      try {
        const data = await getLeads(
          scoreSort !== 'none'
            ? {
                status: selectedStatusFilter !== 'all' ? selectedStatusFilter : undefined,
                sortByScore: true,
                order: scoreSort,
              }
            : undefined
        );
        if (isMounted) setLeads(data);
      } catch (err: unknown) {
        if (isMounted) setError(err instanceof Error ? err.message : 'Failed to load saved leads.');
      } finally {
        if (isMounted) setIsLoading(false);
      }
    }
    load();
    return () => { isMounted = false; };
  }, [isLoaded, isSignedIn, scoreSort, selectedStatusFilter]);

  const handleOpenEdit = (lead: Lead) => {
    setEditingLead(lead);
    setEditNotes(lead.notes || '');
    setEditFollowUp(lead.follow_up_date ? lead.follow_up_date.substring(0, 10) : '');
    setEditStatus(lead.status);
  };

  const handleSaveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingLead) return;
    setIsUpdating(true);
    try {
      const updated = await updateLead(editingLead.id, {
        status: editStatus,
        notes: editNotes,
        follow_up_date: editFollowUp ? new Date(editFollowUp).toISOString() : null,
      });
      setLeads((prev) => prev.map((l) => {
        if (l.id !== updated.id) return l;
        // Single-lead responses don't carry latest-score metadata; preserve it.
        return {
          ...l,
          ...updated,
          opportunity_score: updated.opportunity_score ?? l.opportunity_score ?? null,
          score_snapshot_id: updated.score_snapshot_id ?? l.score_snapshot_id ?? null,
          score_algorithm_version: updated.score_algorithm_version ?? l.score_algorithm_version ?? null,
        };
      }));
      setEditingLead(null);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Failed to update lead');
    } finally {
      setIsUpdating(false);
    }
  };

  // Refresh list after an audit so the auto-generated score snapshot
  // (and score-sort order) is reflected without a manual page reload.
  const handleAuditComplete = async () => {
    try {
      const data = await getLeads(
        scoreSort !== 'none'
          ? {
              status: selectedStatusFilter !== 'all' ? selectedStatusFilter : undefined,
              sortByScore: true,
              order: scoreSort,
            }
          : undefined
      );
      setLeads(data);
    } catch {
      // Keep the current list; a manual refresh still works via reload.
    }
  };

  const handleDelete = async (leadId: number) => {
    try {
      await deleteLead(leadId);
      setLeads((prev) => prev.filter((l) => l.id !== leadId));
      setDeletingLeadId(null);
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : 'Failed to delete lead');
    }
  };

  const filteredAndSortedLeads = useMemo(() => {
    let items = [...leads];

    if (selectedStatusFilter !== 'all') {
      items = items.filter((l) => l.status === selectedStatusFilter);
    }

    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      items = items.filter(
        (l) =>
          l.business.name.toLowerCase().includes(q) ||
          l.business.city.toLowerCase().includes(q) ||
          (l.notes && l.notes.toLowerCase().includes(q))
      );
    }

    // When score sorting is active, order comes from the backend
    // (preserved through filters); otherwise sort by name as before.
    if (scoreSort === 'none') {
      items.sort((a, b) => {
        const comp = a.business.name.localeCompare(b.business.name);
        return sortOrder === 'asc' ? comp : -comp;
      });
    }

    return items;
  }, [leads, selectedStatusFilter, searchQuery, sortOrder, scoreSort]);

  return (
    <div className="flex h-screen bg-abyss text-bone">
      <Sidebar activeTab="saved" />

      <main className="flex-1 overflow-y-auto pt-16 md:pt-0">
        <header className="flex items-end justify-between border-b border-line px-6 py-6">
          <div>
            <p className="pl-eyebrow">04 — Pipeline</p>
            <h2 className="pl-display mt-2 text-2xl uppercase text-bone">Saved Leads</h2>
            <p className="mt-1 text-xs text-mist">Manage your saved prospect pipeline</p>
          </div>
          <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-fog">{leads.length} total</span>
        </header>

        <div className="p-6 space-y-6">
          <div className="flex flex-col md:flex-row gap-4 items-start md:items-center justify-between bg-panel/50 border border-line/80 p-4 rounded-[2px]">
            <div className="flex flex-wrap items-center gap-2">
              <span className="pl-eyebrow mr-1">Pipeline</span>
              {STATUSES.map((st) => (
                <button
                  key={st.value}
                  type="button"
                  data-active={selectedStatusFilter === st.value}
                  aria-pressed={selectedStatusFilter === st.value}
                  onClick={() => setSelectedStatusFilter(st.value)}
                  className="pl-chip capitalize"
                >
                  {st.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
              <input
                type="text"
                aria-label="Search saved leads by business, city, or notes"
                placeholder="Search leads..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="bg-abyss border border-line rounded px-3 py-1.5 text-xs text-bone-dim focus:outline-none focus:border-line-strong w-full md:w-48"
              />

              <select
                value={sortOrder}
                aria-label="Sort leads by name"
                disabled={scoreSort !== 'none'}
                onChange={(e) => setSortOrder(e.target.value as 'asc' | 'desc')}
                className="bg-abyss border border-line rounded px-3 py-1.5 text-xs text-bone-dim focus:outline-none focus:border-line-strong disabled:opacity-40"
              >
                <option value="asc">Name (A-Z)</option>
                <option value="desc">Name (Z-A)</option>
              </select>

              <select
                value={scoreSort}
                onChange={(e) => setScoreSort(e.target.value as 'none' | 'desc' | 'asc')}
                className="bg-abyss border border-line rounded px-3 py-1.5 text-xs text-bone-dim focus:outline-none focus:border-line-strong"
                aria-label="Sort by opportunity score"
              >
                <option value="none">Score: off</option>
                <option value="desc">Opportunity score (high → low)</option>
                <option value="asc">Opportunity score (low → high)</option>
              </select>
            </div>
          </div>

          {error && (
            <div className="text-red-400 text-sm bg-red-950/20 p-4 rounded-[2px] border border-red-900/50 flex justify-between items-center">
              <span>{error}</span>
            </div>
          )}

          {isLoading ? (
            <div className="text-center py-20 border border-line/60 rounded-[2px]">
              <div className="inline-block animate-spin w-6 h-6 border-2 border-mist border-t-bone-dim rounded-full mb-2"></div>
              <p className="text-sm text-fog">Loading saved leads...</p>
            </div>
          ) : filteredAndSortedLeads.length === 0 ? (
            <div className="text-center py-20 border border-dashed border-line rounded-[2px]">
              <p className="text-fog font-medium">No saved leads found</p>
              <p className="text-xs text-mist mt-1">Discover businesses and save them as leads from the discovery tab.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {filteredAndSortedLeads.map((lead) => (
                <div
                  key={lead.id}
                  className="border border-line bg-panel rounded-[2px] p-4 hover:border-line-strong transition flex flex-col justify-between"
                >
                  <div>
                    <div className="flex justify-between items-start mb-2">
                      <h3 className="text-lg font-semibold text-bone">{lead.business.name}</h3>
                      <span className={`text-[10px] px-2 py-0.5 rounded uppercase font-bold tracking-wider ${
                        lead.status === 'new' ? 'bg-bone/[0.06] text-bone border border-bone/35' :
                        lead.status === 'contacted' ? 'bg-amber-300/[0.07] text-amber-200 border border-amber-300/30' :
                        lead.status === 'interested' ? 'bg-bone/[0.04] text-bone-dim border border-line-strong' :
                        lead.status === 'converted' ? 'bg-emerald-400/[0.07] text-emerald-300 border border-emerald-400/30' :
                        'bg-panel-3 text-fog border border-line-strong'
                      }`}>
                        {lead.status.replace('_', ' ')}
                      </span>
                    </div>

                    <p className="text-sm text-fog capitalize mb-1">{lead.business.category}</p>
                    <p className="text-xs text-mist mb-3">{lead.business.address || 'Address not specified'}, {lead.business.city}</p>

                    <div className="flex items-center gap-2 mb-3">
                      <WebsiteStatusBadge status={lead.business.website_status} />
                    </div>

                    <div className="mb-3">
                      {lead.opportunity_score != null ? (
                        <p className="text-xs text-bone-dim">
                          Opportunity score:{' '}
                          <span className="font-semibold text-bone">{lead.opportunity_score}</span>
                          <span className="text-mist"> / 100</span>
                          <span className="block text-[10px] text-mist mt-0.5">
                            Observed website improvement opportunities
                          </span>
                        </p>
                      ) : (
                        <p className="text-xs text-mist">Not scored</p>
                      )}
                    </div>

                    <div className="pt-3 border-t border-line space-y-1.5 text-xs">
                      {lead.business.phone && (
                        <p className="text-bone-dim">
                          <span className="mr-2 font-mono text-[9px] uppercase tracking-[0.2em] text-mist">Tel</span>
                          {lead.business.phone}
                        </p>
                      )}
                      {lead.business.website ? (
                        <p className="truncate">
                          <span className="mr-2 font-mono text-[9px] uppercase tracking-[0.2em] text-mist">Web</span>
                          <a href={lead.business.website} target="_blank" rel="noopener noreferrer" className="text-bone underline decoration-line-strong underline-offset-4 transition-colors hover:decoration-bone">
                            {lead.business.website}
                          </a>
                        </p>
                      ) : (
                        <p className="text-mist">
                          <span className="mr-2 font-mono text-[9px] uppercase tracking-[0.2em]">Web</span>
                          No website linked
                        </p>
                      )}
                    </div>

                    {lead.notes && (
                      <div className="mt-3 bg-abyss border border-line/80 p-2.5 rounded text-xs text-bone-dim">
                        <span className="text-[10px] text-mist block mb-0.5 uppercase tracking-wider font-semibold">Notes:</span>
                        <p className="italic">{lead.notes}</p>
                      </div>
                    )}

                    {lead.follow_up_date && (
                      <p className="text-[11px] text-amber-400/90 mt-2">
                        <span className="mr-2 font-mono text-[9px] uppercase tracking-[0.2em] text-amber-200/60">Follow-up</span>{new Date(lead.follow_up_date).toLocaleDateString()}
                      </p>
                    )}
                  </div>

                  <div className="mt-6 pt-3 border-t border-line flex justify-between items-center">
                    <span className="text-[10px] text-mist">Saved: {new Date(lead.created_at).toLocaleDateString()}</span>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => setAuditingLead(lead)}
                        className="px-2.5 py-1 bg-line hover:bg-line-strong text-bone-dim text-xs rounded transition"
                      >
                        Audit
                      </button>
                      <button
                        onClick={() => handleOpenEdit(lead)}
                        className="px-2.5 py-1 bg-line hover:bg-line-strong text-bone-dim text-xs rounded transition"
                      >
                        Edit
                      </button>
                      <button
                        onClick={() => setDeletingLeadId(lead.id)}
                        className="px-2.5 py-1 bg-red-950/40 hover:bg-red-950/70 text-red-400 border border-red-900/60 text-xs rounded transition"
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </main>

      {auditingLead && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-panel border border-line rounded-[2px] max-w-4xl w-full p-6 shadow-2xl">
            <WebsiteAuditPanel
              leadId={auditingLead.id}
              businessName={auditingLead.business.name}
              hasWebsite={!!auditingLead.business.website}
              websiteStatus={auditingLead.business.website_status}
              onAuditComplete={handleAuditComplete}
            />
            <div className="flex justify-end mt-6">
              <button
                onClick={() => setAuditingLead(null)}
                className="px-4 py-2 bg-line hover:bg-line-strong text-bone-dim text-xs rounded transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {editingLead && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-panel border border-line rounded-[2px] max-w-md w-full p-6 space-y-4 shadow-2xl">
            <h3 className="text-lg font-semibold text-bone">Edit Lead: {editingLead.business.name}</h3>

            <form onSubmit={handleSaveEdit} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-fog mb-1">Status</label>
                <select
                  value={editStatus}
                  onChange={(e) => setEditStatus(e.target.value as LeadStatus)}
                  className="w-full bg-abyss border border-line rounded p-2 text-xs text-bone-dim focus:outline-none focus:border-line-strong capitalize"
                >
                  <option value="new">New</option>
                  <option value="contacted">Contacted</option>
                  <option value="interested">Interested</option>
                  <option value="converted">Converted</option>
                  <option value="not_interested">Not Interested</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-fog mb-1">Follow-up Date</label>
                <input
                  type="date"
                  value={editFollowUp}
                  onChange={(e) => setEditFollowUp(e.target.value)}
                  className="w-full bg-abyss border border-line rounded p-2 text-xs text-bone-dim focus:outline-none focus:border-line-strong"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-fog mb-1">Notes</label>
                <textarea
                  rows={4}
                  value={editNotes}
                  onChange={(e) => setEditNotes(e.target.value)}
                  placeholder="Add notes..."
                  className="w-full bg-abyss border border-line rounded p-2 text-xs text-bone-dim focus:outline-none focus:border-line-strong"
                />
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setEditingLead(null)}
                  className="px-4 py-2 bg-line hover:bg-line-strong text-bone-dim text-xs rounded transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isUpdating}
                  className="px-4 py-2 bg-bone hover:bg-bone-dim text-abyss text-xs font-medium rounded transition"
                >
                  {isUpdating ? 'Saving...' : 'Save Changes'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {deletingLeadId !== null && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-panel border border-line rounded-[2px] max-w-sm w-full p-6 space-y-4 shadow-2xl">
            <h3 className="text-lg font-semibold text-bone">Confirm Deletion</h3>
            <p className="text-sm text-fog">Are you sure you want to delete this saved lead? This action cannot be undone.</p>
            <div className="flex justify-end gap-3 pt-2">
              <button
                onClick={() => setDeletingLeadId(null)}
                className="px-4 py-2 bg-line hover:bg-line-strong text-bone-dim text-xs rounded transition"
              >
                Cancel
              </button>
              <button
                onClick={() => handleDelete(deletingLeadId)}
                className="px-4 py-2 bg-red-600 hover:bg-red-700 text-white text-xs font-medium rounded transition"
              >
                Delete Lead
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
