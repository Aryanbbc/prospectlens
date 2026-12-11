"use client";

import { useState, useEffect, useRef } from 'react';
import Link from 'next/link';
import { Sidebar } from '@/components/Sidebar';
import { getInsights } from '@/services/api';
import { InsightsResponse } from '@/types/intelligence';

function fmtDate(iso: string | null): string {
  if (!iso) return 'Date unavailable';
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? 'Date unavailable' : d.toLocaleDateString();
}

function fmtDateTime(iso: string): string {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? '' : d.toLocaleString();
}

function EmptyState({ children }: { children: string }) {
  return (
    <div className="text-center py-8 border border-dashed border-zinc-800 rounded-lg">
      <p className="text-sm text-zinc-500">{children}</p>
    </div>
  );
}

function SectionHeader({ title, context }: { title: string; context?: string }) {
  return (
    <div className="mb-3">
      <h3 className="text-base font-semibold text-zinc-100">{title}</h3>
      {context && <p className="text-xs text-zinc-500 mt-0.5">{context}</p>}
    </div>
  );
}

function LeadLink() {
  return (
    <Link
      href="/leads"
      className="text-xs text-blue-400 hover:underline shrink-0 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-400 focus-visible:ring-offset-2 focus-visible:ring-offset-zinc-900"
    >
      View saved lead →
    </Link>
  );
}

const badge =
  'text-[10px] px-2 py-0.5 rounded uppercase font-bold tracking-wider border';

export default function IntelligencePage() {
  const [data, setData] = useState<InsightsResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const mountedRef = useRef(true);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const handleRefresh = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const insights = await getInsights(10);
      if (mountedRef.current) setData(insights);
    } catch (err: unknown) {
      if (mountedRef.current) {
        setError(err instanceof Error ? err.message : 'Failed to load intelligence insights.');
      }
    } finally {
      if (mountedRef.current) setIsLoading(false);
    }
  };

  useEffect(() => {
    let isMounted = true;
    async function load() {
      setIsLoading(true);
      setError(null);
      try {
        const insights = await getInsights(10);
        if (isMounted) setData(insights);
      } catch (err: unknown) {
        if (isMounted) setError(err instanceof Error ? err.message : 'Failed to load intelligence insights.');
      } finally {
        if (isMounted) setIsLoading(false);
      }
    }
    load();
    return () => { isMounted = false; };
  }, []);

  const metrics = data
    ? [
        { label: 'Total Leads', value: data.summary.total_leads, tone: 'text-zinc-100' },
        { label: 'Scored Leads', value: data.summary.scored_leads, tone: 'text-zinc-100' },
        { label: 'Critical Leads', value: data.summary.critical_leads, tone: 'text-red-400' },
        { label: 'Critical Findings', value: data.summary.critical_findings, tone: 'text-red-400' },
        { label: 'Stale Audit Leads', value: data.summary.stale_audit_leads, tone: 'text-amber-300' },
        { label: 'Unknown Audit Age', value: data.summary.unknown_audit_age_leads, tone: 'text-zinc-400' },
      ]
    : [];

  return (
    <div className="flex h-screen bg-zinc-950 text-zinc-100">
      <Sidebar activeTab="overview" />

      <main className="flex-1 overflow-y-auto">
        <header className="border-b border-zinc-800 p-6 flex flex-wrap justify-between items-start gap-4">
          <div>
            <h2 className="text-xl font-semibold">Intelligence Overview</h2>
            <p className="text-xs text-zinc-500 mt-0.5">
              Evidence-backed insights into your saved business opportunities.
            </p>
            {data && (
              <p className="text-[11px] text-zinc-600 mt-1">
                Generated {fmtDateTime(data.generated_at)}
              </p>
            )}
          </div>
          <button
            onClick={handleRefresh}
            disabled={isLoading}
            className="px-3 py-1.5 bg-zinc-800 hover:bg-zinc-700 disabled:opacity-50 text-zinc-200 text-xs rounded transition focus:outline-none focus:ring-1 focus:ring-zinc-500"
          >
            {isLoading ? 'Refreshing…' : 'Refresh'}
          </button>
        </header>

        <div className="p-6 space-y-8 max-w-6xl">
          {error && (
            <div className="text-red-400 text-sm bg-red-950/20 p-4 rounded-lg border border-red-900/50 flex justify-between items-center gap-4">
              <span>{error}</span>
              <button
                onClick={handleRefresh}
                className="text-xs text-zinc-200 bg-red-900/40 hover:bg-red-900/60 px-3 py-1.5 rounded transition shrink-0 focus:outline-none focus:ring-1 focus:ring-red-400"
              >
                Retry
              </button>
            </div>
          )}

          {isLoading ? (
            <div className="text-center py-20 border border-zinc-800/60 rounded-lg">
              <div className="inline-block animate-spin w-6 h-6 border-2 border-zinc-500 border-t-zinc-200 rounded-full mb-2"></div>
              <p className="text-sm text-zinc-400">Loading intelligence insights…</p>
            </div>
          ) : data ? (
            <>
              {/* Overview metrics — values exactly as returned by the API */}
              <section aria-label="Overview metrics">
                <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3">
                  {metrics.map((m) => (
                    <div key={m.label} className="border border-zinc-800 bg-zinc-900 rounded-lg p-4">
                      <p className="text-[10px] uppercase tracking-wider text-zinc-500 font-semibold">{m.label}</p>
                      <p className={`text-2xl font-semibold mt-1.5 ${m.tone}`}>{m.value}</p>
                    </div>
                  ))}
                </div>
              </section>

              {/* Critical findings */}
              <section aria-label="Critical findings">
                <SectionHeader
                  title="Critical Findings"
                  context="Findings from the latest recorded audit for each lead. Recorded audit evidence — not independently re-verified against the live website."
                />
                {data.critical_findings.length === 0 ? (
                  <EmptyState>None. No critical findings on the latest recorded audits.</EmptyState>
                ) : (
                  <div className="border border-zinc-800 rounded-lg divide-y divide-zinc-800 bg-zinc-900">
                    {data.critical_findings.map((f, i) => (
                      <div key={`${f.lead_id}-${f.signal_id}-${f.audit_id}-${i}`} className="p-4 flex flex-wrap justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold text-zinc-100 break-words">{f.business_name}</span>
                            <span className="text-[10px] px-2 py-0.5 rounded uppercase font-bold tracking-wider bg-red-950 text-red-400 border border-red-900">
                              {f.severity}
                            </span>
                            <span className={`${badge} bg-zinc-800 text-zinc-400 border-zinc-700`}>{f.category}</span>
                          </div>
                          <p className="text-sm text-zinc-200 mt-1.5">
                            {f.title ?? 'Signal metadata unavailable'}
                          </p>
                          <p className="text-xs text-zinc-500 mt-0.5 max-w-xl break-words">
                            {f.explanation ?? 'Signal metadata unavailable for this finding.'}
                          </p>
                          <p className="text-[11px] text-zinc-600 mt-1.5">
                            Latest audit #{f.audit_id} · {f.audit_status} · {fmtDate(f.audit_created_at)}
                            {f.metadata_source === 'current_definition' && ' · current signal definition'}
                          </p>
                        </div>
                        <LeadLink />
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Highest opportunity scores */}
              <section aria-label="Highest opportunity scores">
                <SectionHeader
                  title="Highest Opportunity Scores"
                  context="Observed website improvement opportunities"
                />
                {data.high_priority_leads.length === 0 ? (
                  <EmptyState>No scored opportunities yet. Scores appear after a website audit is scored.</EmptyState>
                ) : (
                  <div className="border border-zinc-800 rounded-lg divide-y divide-zinc-800 bg-zinc-900">
                    {data.high_priority_leads.map((l) => (
                      <div key={l.lead_id} className="p-4 flex flex-wrap justify-between gap-3 items-start">
                        <div className="min-w-0">
                          <p className="font-semibold text-zinc-100 break-words">{l.business_name}</p>
                          <p className="text-xs text-zinc-500 mt-0.5 capitalize">{l.business_city} · {l.score_status.replace('_', ' ')}</p>
                          <p className="text-[11px] text-zinc-600 mt-1.5">
                            Snapshot {fmtDate(l.snapshot_created_at)} · algorithm v{l.algorithm_version}
                            {l.source_audit_id != null && (
                              <> · Source audit #{l.source_audit_id}
                                {l.source_audit_status ? ` (${l.source_audit_status}` : ''}
                                {l.source_audit_status ? `, ${fmtDate(l.source_audit_created_at)})` : ''}
                              </>
                            )}
                          </p>
                        </div>
                        <div className="flex items-center gap-4 shrink-0">
                          <p className="text-right">
                            <span className="text-xl font-semibold text-zinc-100">{l.opportunity_score}</span>
                            <span className="text-xs text-zinc-500"> / 100</span>
                          </p>
                          <LeadLink />
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Stale audit evidence */}
              <section aria-label="Stale audit evidence">
                <SectionHeader
                  title="Stale Audit Evidence"
                  context="Audit evidence older than 90 days. Re-audit recommended."
                />
                {data.stale_audits.length === 0 ? (
                  <EmptyState>None. All latest audits are within the 90-day evidence window.</EmptyState>
                ) : (
                  <div className="border border-zinc-800 rounded-lg divide-y divide-zinc-800 bg-zinc-900">
                    {data.stale_audits.map((a) => (
                      <div key={a.lead_id} className="p-4 flex flex-wrap justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold text-zinc-100 break-words">{a.business_name}</span>
                            <span className={`${badge} bg-amber-950 text-amber-400 border border-amber-900`}>Stale</span>
                            <span className={`${badge} bg-zinc-800 text-zinc-400 border-zinc-700`}>{a.audit_status}</span>
                          </div>
                          <p className="text-xs text-zinc-500 mt-1.5">
                            Audit #{a.audit_id} · {fmtDate(a.audit_created_at)}
                            {a.audit_age_days != null && <> · {a.audit_age_days} days old</>}
                          </p>
                          <p className="text-[11px] text-zinc-600 mt-0.5">
                            {a.latest_snapshot_id != null
                              ? `Latest score ${a.latest_score ?? '—'} (snapshot #${a.latest_snapshot_id}, ${fmtDate(a.latest_snapshot_created_at)})`
                              : 'No score snapshot recorded'}
                          </p>
                        </div>
                        <LeadLink />
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Unknown audit age */}
              <section aria-label="Unknown audit age">
                <SectionHeader
                  title="Unknown Audit Age"
                  context="The latest recorded audit has no timestamp, so its age cannot be determined."
                />
                {data.unknown_age_audits.length === 0 ? (
                  <EmptyState>None. Every latest audit has a recorded timestamp.</EmptyState>
                ) : (
                  <div className="border border-zinc-800 rounded-lg divide-y divide-zinc-800 bg-zinc-900">
                    {data.unknown_age_audits.map((a) => (
                      <div key={a.lead_id} className="p-4 flex flex-wrap justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold text-zinc-100 break-words">{a.business_name}</span>
                            <span className={`${badge} bg-zinc-800 text-zinc-400 border border-zinc-700`}>Audit age unknown</span>
                            <span className={`${badge} bg-zinc-800 text-zinc-400 border-zinc-700`}>{a.audit_status}</span>
                          </div>
                          <p className="text-xs text-zinc-500 mt-1.5">Audit #{a.audit_id} · no recorded audit date</p>
                        </div>
                        <LeadLink />
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Category breakdown */}
              <section aria-label="Category breakdown">
                <SectionHeader
                  title="Category Breakdown"
                  context="All-severity findings from latest audits — not limited to critical findings above."
                />
                {data.category_breakdown.length === 0 ? (
                  <EmptyState>No findings recorded on latest audits yet.</EmptyState>
                ) : (
                  <div className="border border-zinc-800 rounded-lg divide-y divide-zinc-800 bg-zinc-900">
                    {data.category_breakdown.map((c) => (
                      <div key={`${c.category}-${c.signal_id}`} className="px-4 py-3 flex flex-wrap justify-between gap-2 items-baseline">
                        <div className="min-w-0">
                          <span className="text-sm font-medium text-zinc-200 capitalize">{c.category}</span>
                          <span className="text-xs text-zinc-500 ml-2 break-words">{c.title ?? c.signal_id}</span>
                          <span className="text-[10px] text-zinc-600 ml-2 uppercase tracking-wider">{c.severity}</span>
                        </div>
                        <p className="text-xs text-zinc-400 shrink-0">
                          {c.affected_leads} affected lead{c.affected_leads === 1 ? '' : 's'} · {c.finding_count} finding{c.finding_count === 1 ? '' : 's'}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          ) : null}
        </div>
      </main>
    </div>
  );
}
