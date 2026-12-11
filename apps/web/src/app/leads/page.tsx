"use client";

import { useState, useEffect, useMemo } from 'react';
import { Sidebar } from '@/components/Sidebar';
import { getLeads, updateLead, deleteLead } from '@/services/api';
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

  useEffect(() => {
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
  }, [scoreSort, selectedStatusFilter]);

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
    <div className="flex h-screen bg-zinc-950 text-zinc-100">
      <Sidebar activeTab="saved" />

      <main className="flex-1 overflow-y-auto">
        <header className="border-b border-zinc-800 p-6 flex justify-between items-center">
          <div>
            <h2 className="text-xl font-semibold">Saved Leads</h2>
            <p className="text-xs text-zinc-500 mt-0.5">Manage your saved prospect pipeline</p>
          </div>
          <span className="text-xs text-zinc-500">{leads.length} total leads</span>
        </header>

        <div className="p-6 space-y-6">
          <div className="flex flex-col md:flex-row gap-4 items-start md:items-center justify-between bg-zinc-900/50 border border-zinc-800/80 p-4 rounded-lg">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-zinc-400 mr-1">Pipeline:</span>
              {STATUSES.map((st) => (
                <button
                  key={st.value}
                  onClick={() => setSelectedStatusFilter(st.value)}
                  className={`text-xs px-3 py-1.5 rounded-full border transition capitalize ${
                    selectedStatusFilter === st.value
                      ? 'bg-zinc-800 text-zinc-100 border-zinc-600 font-medium'
                      : 'text-zinc-400 border-zinc-800 hover:border-zinc-700'
                  }`}
                >
                  {st.label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
              <input
                type="text"
                placeholder="Search leads..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs text-zinc-200 focus:outline-none focus:border-zinc-700 w-full md:w-48"
              />

              <select
                value={sortOrder}
                disabled={scoreSort !== 'none'}
                onChange={(e) => setSortOrder(e.target.value as 'asc' | 'desc')}
                className="bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs text-zinc-300 focus:outline-none focus:border-zinc-700 disabled:opacity-40"
              >
                <option value="asc">Name (A-Z)</option>
                <option value="desc">Name (Z-A)</option>
              </select>

              <select
                value={scoreSort}
                onChange={(e) => setScoreSort(e.target.value as 'none' | 'desc' | 'asc')}
                className="bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs text-zinc-300 focus:outline-none focus:border-zinc-700"
                aria-label="Sort by opportunity score"
              >
                <option value="none">Score: off</option>
                <option value="desc">Opportunity score (high → low)</option>
                <option value="asc">Opportunity score (low → high)</option>
              </select>
            </div>
          </div>

          {error && (
            <div className="text-red-400 text-sm bg-red-950/20 p-4 rounded-lg border border-red-900/50 flex justify-between items-center">
              <span>{error}</span>
            </div>
          )}

          {isLoading ? (
            <div className="text-center py-20 border border-zinc-800/60 rounded-lg">
              <div className="inline-block animate-spin w-6 h-6 border-2 border-zinc-500 border-t-zinc-200 rounded-full mb-2"></div>
              <p className="text-sm text-zinc-400">Loading saved leads...</p>
            </div>
          ) : filteredAndSortedLeads.length === 0 ? (
            <div className="text-center py-20 border border-dashed border-zinc-800 rounded-lg">
              <p className="text-zinc-400 font-medium">No saved leads found</p>
              <p className="text-xs text-zinc-600 mt-1">Discover businesses and save them as leads from the discovery tab.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {filteredAndSortedLeads.map((lead) => (
                <div
                  key={lead.id}
                  className="border border-zinc-800 bg-zinc-900 rounded-lg p-4 hover:border-zinc-700 transition flex flex-col justify-between"
                >
                  <div>
                    <div className="flex justify-between items-start mb-2">
                      <h3 className="text-lg font-semibold text-zinc-100">{lead.business.name}</h3>
                      <span className={`text-[10px] px-2 py-0.5 rounded uppercase font-bold tracking-wider ${
                        lead.status === 'new' ? 'bg-blue-950 text-blue-400 border border-blue-900' :
                        lead.status === 'contacted' ? 'bg-amber-950 text-amber-400 border border-amber-900' :
                        lead.status === 'interested' ? 'bg-purple-950 text-purple-400 border border-purple-900' :
                        lead.status === 'converted' ? 'bg-emerald-950 text-emerald-400 border border-emerald-900' :
                        'bg-zinc-800 text-zinc-400 border border-zinc-700'
                      }`}>
                        {lead.status.replace('_', ' ')}
                      </span>
                    </div>

                    <p className="text-sm text-zinc-400 capitalize mb-1">{lead.business.category}</p>
                    <p className="text-xs text-zinc-500 mb-3">{lead.business.address || 'Address not specified'}, {lead.business.city}</p>

                    <div className="flex items-center gap-2 mb-3">
                      <WebsiteStatusBadge status={lead.business.website_status} />
                    </div>

                    <div className="mb-3">
                      {lead.opportunity_score != null ? (
                        <p className="text-xs text-zinc-300">
                          Opportunity score:{' '}
                          <span className="font-semibold text-zinc-100">{lead.opportunity_score}</span>
                          <span className="text-zinc-500"> / 100</span>
                          <span className="block text-[10px] text-zinc-500 mt-0.5">
                            Observed website improvement opportunities
                          </span>
                        </p>
                      ) : (
                        <p className="text-xs text-zinc-500">Not scored</p>
                      )}
                    </div>

                    <div className="pt-3 border-t border-zinc-800 space-y-1.5 text-xs">
                      {lead.business.phone && (
                        <p className="text-zinc-300">📞 {lead.business.phone}</p>
                      )}
                      {lead.business.website ? (
                        <a href={lead.business.website} target="_blank" rel="noopener noreferrer" className="text-blue-400 hover:underline block truncate">
                          🌐 {lead.business.website}
                        </a>
                      ) : (
                        <p className="text-zinc-500">🌐 No website linked</p>
                      )}
                    </div>

                    {lead.notes && (
                      <div className="mt-3 bg-zinc-950 border border-zinc-800/80 p-2.5 rounded text-xs text-zinc-300">
                        <span className="text-[10px] text-zinc-500 block mb-0.5 uppercase tracking-wider font-semibold">Notes:</span>
                        <p className="italic">{lead.notes}</p>
                      </div>
                    )}

                    {lead.follow_up_date && (
                      <p className="text-[11px] text-amber-400/90 mt-2">
                        📅 Follow-up: {new Date(lead.follow_up_date).toLocaleDateString()}
                      </p>
                    )}
                  </div>

                  <div className="mt-6 pt-3 border-t border-zinc-800 flex justify-between items-center">
                    <span className="text-[10px] text-zinc-600">Saved: {new Date(lead.created_at).toLocaleDateString()}</span>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => setAuditingLead(lead)}
                        className="px-2.5 py-1 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs rounded transition"
                      >
                        Audit
                      </button>
                      <button
                        onClick={() => handleOpenEdit(lead)}
                        className="px-2.5 py-1 bg-zinc-800 hover:bg-zinc-700 text-zinc-200 text-xs rounded transition"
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
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg max-w-4xl w-full p-6 shadow-2xl">
            <WebsiteAuditPanel
              leadId={auditingLead.id}
              businessName={auditingLead.business.name}
              hasWebsite={!!auditingLead.business.website}
              websiteStatus={auditingLead.business.website_status}
            />
            <div className="flex justify-end mt-6">
              <button
                onClick={() => setAuditingLead(null)}
                className="px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs rounded transition"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {editingLead && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4 z-50">
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg max-w-md w-full p-6 space-y-4 shadow-2xl">
            <h3 className="text-lg font-semibold text-zinc-100">Edit Lead: {editingLead.business.name}</h3>

            <form onSubmit={handleSaveEdit} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1">Status</label>
                <select
                  value={editStatus}
                  onChange={(e) => setEditStatus(e.target.value as LeadStatus)}
                  className="w-full bg-zinc-950 border border-zinc-800 rounded p-2 text-xs text-zinc-200 focus:outline-none focus:border-zinc-700 capitalize"
                >
                  <option value="new">New</option>
                  <option value="contacted">Contacted</option>
                  <option value="interested">Interested</option>
                  <option value="converted">Converted</option>
                  <option value="not_interested">Not Interested</option>
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1">Follow-up Date</label>
                <input
                  type="date"
                  value={editFollowUp}
                  onChange={(e) => setEditFollowUp(e.target.value)}
                  className="w-full bg-zinc-950 border border-zinc-800 rounded p-2 text-xs text-zinc-200 focus:outline-none focus:border-zinc-700"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1">Notes</label>
                <textarea
                  rows={4}
                  value={editNotes}
                  onChange={(e) => setEditNotes(e.target.value)}
                  placeholder="Add notes..."
                  className="w-full bg-zinc-950 border border-zinc-800 rounded p-2 text-xs text-zinc-200 focus:outline-none focus:border-zinc-700"
                />
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setEditingLead(null)}
                  className="px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs rounded transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isUpdating}
                  className="px-4 py-2 bg-zinc-100 hover:bg-zinc-200 text-zinc-950 text-xs font-medium rounded transition"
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
          <div className="bg-zinc-900 border border-zinc-800 rounded-lg max-w-sm w-full p-6 space-y-4 shadow-2xl">
            <h3 className="text-lg font-semibold text-zinc-100">Confirm Deletion</h3>
            <p className="text-sm text-zinc-400">Are you sure you want to delete this saved lead? This action cannot be undone.</p>
            <div className="flex justify-end gap-3 pt-2">
              <button
                onClick={() => setDeletingLeadId(null)}
                className="px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 text-xs rounded transition"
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
