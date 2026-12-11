"use client";

import { useEffect, useRef, useState, useCallback } from 'react';
import { setOptions, importLibrary } from '@googlemaps/js-api-loader';
import { MarkerClusterer } from '@googlemaps/markerclusterer';
import { Sidebar } from '@/components/Sidebar';
import { WebsiteStatusBadge } from '@/components/WebsiteStatusBadge';
import { searchBusinesses, saveLead, runWebsiteAudit } from '@/services/api';
import { Business } from '@/types/business';
import type { WebsiteAuditResult } from '@/types/website-audit';
import { loadDiscoveryDefaults } from '@/lib/preferences';

const CATEGORIES = ['cafe', 'restaurant', 'dentist', 'gym', 'salon', 'hotel', 'pharmacy', 'supermarket'] as const;
const STATUS_FILTERS = ['All', 'Website listed', 'No website listed', 'Unknown'] as const;
type StatusFilter = (typeof STATUS_FILTERS)[number];

const DEFAULT_CENTER = { lat: 16.5062, lng: 80.648 }; // Vijayawada viewport only
const GOOGLE_MAPS_API_KEY = process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY;
const GOOGLE_MAP_ID = process.env.NEXT_PUBLIC_GOOGLE_MAP_ID || 'DEMO_MAP_ID';

type MapStatus = 'loading' | 'ready' | 'missing-key' | 'error';

function escapeHtml(value: string): string {
  return value
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function markerColor(status: Business['website_status']): string {
  if (status === 'Website listed') return '#ece7db';
  if (status === 'No website listed') return '#d97706';
  return '#71717a';
}

function businessKey(b: Business): string {
  return b.osm_id ?? `${b.name}-${b.latitude}-${b.longitude}`;
}

function googleMapsSearchUrl(b: Business): string {
  if (b.latitude != null && b.longitude != null) {
    return `https://www.google.com/maps/search/?api=1&query=${b.latitude}%2C${b.longitude}`;
  }
  const query = [b.name, b.address, b.city].filter(Boolean).join(', ');
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`;
}

export default function MapPage() {
  const [city, setCity] = useState('Vijayawada, India');
  const [category, setCategory] = useState<string>('cafe');
  const [limit, setLimit] = useState(50);

  // Settings → discovery defaults (applied once, post-hydration).
  // Post-hydration load avoids SSR/client value mismatch on controlled inputs.
  /* eslint-disable react-hooks/set-state-in-effect -- one-time preference load */
  useEffect(() => {
    const d = loadDiscoveryDefaults();
    setCity(d.city);
    setCategory(d.category);
    setLimit(d.limit);
  }, []);
  /* eslint-enable react-hooks/set-state-in-effect */
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('All');
  const [results, setResults] = useState<Business[]>([]);
  const [selected, setSelected] = useState<Business | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [mobileView, setMobileView] = useState<'map' | 'list'>('map');
  const [savedLeadIds, setSavedLeadIds] = useState<Record<string, number>>({});
  const [saveState, setSaveState] = useState<'idle' | 'saving' | 'saved'>('idle');
  const [audit, setAudit] = useState<WebsiteAuditResult | null>(null);
  const [isAuditing, setIsAuditing] = useState(false);
  const [mapStatus, setMapStatus] = useState<MapStatus>(() =>
    GOOGLE_MAPS_API_KEY ? 'loading' : 'missing-key'
  );
  const [mapReady, setMapReady] = useState(false);

  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<google.maps.Map | null>(null);
  const clustererRef = useRef<MarkerClusterer | null>(null);
  const markersRef = useRef<Map<string, google.maps.marker.AdvancedMarkerElement>>(new Map());
  const pinElementCtorRef = useRef<typeof google.maps.marker.PinElement | null>(null);
  const infoWindowRef = useRef<google.maps.InfoWindow | null>(null);
  const selectRef = useRef<(b: Business) => void>(() => {});

  const filtered = statusFilter === 'All' ? results : results.filter((b) => b.website_status === statusFilter);
  const mappable = filtered.filter((b) => b.latitude != null && b.longitude != null);

  const selectBusiness = useCallback((b: Business) => {
    setSelected(b);
    setSaveState('idle');
    setAudit(null);
    if (typeof window !== 'undefined' && window.innerWidth < 768) setMobileView('map');
  }, []);

  useEffect(() => {
    selectRef.current = selectBusiness;
  }, [selectBusiness]);

  // --- Google Maps init (client-only, lazy) ---
  useEffect(() => {
    if (!GOOGLE_MAPS_API_KEY) return;
    const markerMap = markersRef.current;
    let cancelled = false;
    const authWindow = window as Window & { gm_authFailure?: () => void };
    authWindow.gm_authFailure = () => {
      if (cancelled) return;
      setError('Google Maps authorization failed. Check that the API key is valid, the Maps JavaScript API is enabled, billing is active, and the key is restricted to this site\'s referrers. See browser console for details.');
      setMapStatus('error');
    };

    (async () => {
      try {
        setOptions({ key: GOOGLE_MAPS_API_KEY, v: 'weekly' });
        const { Map: GoogleMap } = await importLibrary('maps');
        const { PinElement } = await importLibrary('marker');
        if (cancelled || !mapContainerRef.current || mapRef.current) return;

        pinElementCtorRef.current = PinElement;
        const map = new GoogleMap(mapContainerRef.current, {
          center: DEFAULT_CENTER,
          zoom: 12,
          mapId: GOOGLE_MAP_ID,
          gestureHandling: 'greedy',
          mapTypeControl: false,
          streetViewControl: false,
          fullscreenControl: false,
        });

        const renderer = {
          render: ({ count, position }: { count: number; position: google.maps.LatLng }) => {
            const el = document.createElement('div');
            el.textContent = String(count);
            el.style.cssText =
              'display:flex;align-items:center;justify-content:center;width:38px;height:38px;border-radius:9999px;' +
              'background:radial-gradient(circle at 35% 35%, rgba(236,231,219,0.95), rgba(110,106,96,0.92));' +
              'border:2px solid rgba(255,255,255,0.35);color:#fff;font:600 13px Arial,sans-serif;' +
              'box-shadow:0 4px 18px rgba(236,231,219,0.35)';
            return new google.maps.marker.AdvancedMarkerElement({ position, content: el, title: `${count} businesses` });
          },
        };
        const clusterer = new MarkerClusterer({ map, markers: [], renderer });

        mapRef.current = map;
        clustererRef.current = clusterer;
        infoWindowRef.current = new google.maps.InfoWindow();
        setMapStatus('ready');
        setMapReady(true);
      } catch {
        clustererRef.current?.clearMarkers();
        clustererRef.current = null;
        mapRef.current = null;
        pinElementCtorRef.current = null;
        if (!cancelled) {
          setMapStatus('error');
          setMapReady(false);
          setError('Google Maps failed to load. Verify NEXT_PUBLIC_GOOGLE_MAPS_API_KEY, Maps JavaScript API enablement, and billing in Google Cloud Console.');
        }
      }
    })();

    return () => {
      cancelled = true;
      authWindow.gm_authFailure = undefined;
      infoWindowRef.current?.close();
      clustererRef.current?.clearMarkers();
      clustererRef.current = null;
      markerMap.forEach((m) => { m.map = null; });
      markerMap.clear();
      mapRef.current = null;
      pinElementCtorRef.current = null;
      infoWindowRef.current = null;
      setMapReady(false);
    };
  }, []);

  const markersKey = `${mappable.map((b) => `${businessKey(b)}:${b.website_status}`).join('|')}::${selected ? businessKey(selected) : ''}`;

  // --- Render clustered markers for filtered results ---
  useEffect(() => {
    const map = mapRef.current;
    const clusterer = clustererRef.current;
    const PinElement = pinElementCtorRef.current;
    if (!map || !clusterer || !PinElement) return;

    clusterer.clearMarkers();
    markersRef.current.forEach((m) => { m.map = null; });
    markersRef.current.clear();

    const markers: google.maps.marker.AdvancedMarkerElement[] = [];
    for (const b of mappable) {
      if (b.latitude == null || b.longitude == null) continue;
      const isSelected = selected && businessKey(selected) === businessKey(b);
      const pin = new PinElement({
        background: isSelected ? '#ffffff' : markerColor(b.website_status),
        borderColor: 'rgba(255,255,255,0.9)',
        glyphColor: '#ffffff',
        scale: isSelected ? 1.35 : 1.0,
      });
      const marker = new google.maps.marker.AdvancedMarkerElement({
        position: { lat: b.latitude, lng: b.longitude },
        title: b.name,
        content: pin.element,
      });
      marker.addListener('click', () => selectRef.current(b));
      markers.push(marker);
      markersRef.current.set(businessKey(b), marker);
    }
    clusterer.addMarkers(markers);

    if (mappable.length > 0 && !selected) {
      const bounds = new google.maps.LatLngBounds();
      for (const b of mappable) {
        if (b.latitude != null && b.longitude != null) bounds.extend({ lat: b.latitude, lng: b.longitude });
      }
      map.fitBounds(bounds, 48);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mapReady, markersKey]);

  // --- Center + info window for sidebar selection ---
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selected || selected.latitude == null || selected.longitude == null) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const target = { lat: selected.latitude, lng: selected.longitude };
    if (reduced) {
      map.setCenter(target);
    } else {
      map.panTo(target);
    }
    if ((map.getZoom() ?? 0) < 14) map.setZoom(14);

    const marker = markersRef.current.get(businessKey(selected));
    if (marker && infoWindowRef.current) {
      infoWindowRef.current.setContent(
        `<div style="color:#18181b;font-family:Arial,sans-serif"><strong>${escapeHtml(selected.name)}</strong><br/>${escapeHtml(selected.address || 'Address not specified')}, ${escapeHtml(selected.city)}<br/><span style="color:#52525b">${escapeHtml(selected.website_status)}</span></div>`
      );
      infoWindowRef.current.open({ map, anchor: marker });
    }
  }, [selected]);

  useEffect(() => {
    if (!selected) infoWindowRef.current?.close();
  }, [selected]);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError(null);
    setSelected(null);
    try {
      const data = await searchBusinesses(city, category, limit);
      setResults(data);
    } catch {
      setError('Failed to fetch businesses. Please check your API connection and try again.');
      setResults([]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSave = async () => {
    if (!selected) return;
    setSaveState('saving');
    try {
      const lead = await saveLead({ business: selected, status: 'new' });
      setSavedLeadIds((prev) => ({ ...prev, [businessKey(selected)]: lead.id }));
      setSaveState('saved');
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Failed to save lead.';
      if (message.includes('already saved')) {
        setSaveState('saved');
      } else {
        setError(message);
        setSaveState('idle');
      }
    }
  };

  const handleAudit = async () => {
    if (!selected) return;
    const leadId = savedLeadIds[businessKey(selected)];
    if (!leadId) return;
    setIsAuditing(true);
    setError(null);
    try {
      const result = await runWebsiteAudit(leadId);
      setAudit(result);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Website audit failed.');
    } finally {
      setIsAuditing(false);
    }
  };

  const selectedLeadId = selected ? savedLeadIds[businessKey(selected)] : undefined;

  return (
    <div className="flex h-screen bg-abyss text-bone">
      <Sidebar activeTab="map" />

      <main className="flex-1 overflow-y-auto pt-16 md:pt-0 min-w-0">
        <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line/80 px-6 py-6">
          <div>
            <p className="pl-eyebrow">03 — Spatial</p>
            <h1 className="pl-display mt-2 text-2xl uppercase text-bone">Intelligence Map</h1>
            <p className="mt-1 text-xs text-mist">Discover saved-area businesses spatially — markers use real discovery coordinates only.</p>
          </div>
          <div className="flex md:hidden gap-2" role="group" aria-label="Map or list view">
            <button type="button" onClick={() => setMobileView('map')} className={`px-3 py-1.5 rounded text-xs border ${mobileView === 'map' ? 'bg-line border-mist text-bone' : 'border-line text-fog'}`}>Map</button>
            <button type="button" onClick={() => setMobileView('list')} className={`px-3 py-1.5 rounded text-xs border ${mobileView === 'list' ? 'bg-line border-mist text-bone' : 'border-line text-fog'}`}>List</button>
          </div>
        </header>

        <form onSubmit={handleSearch} className="px-6 pt-5 flex flex-wrap gap-3 items-end" aria-label="Discovery search">
          <label className="flex flex-col gap-1 text-[11px] uppercase tracking-wider text-mist font-semibold">
            City / location
            <input value={city} onChange={(e) => setCity(e.target.value)} required className="bg-panel border border-line rounded-[2px] px-3 py-2 text-sm text-bone normal-case tracking-normal focus:outline-none focus:ring-2 focus:ring-bone w-56" placeholder="City, Country" />
          </label>
          <label className="flex flex-col gap-1 text-[11px] uppercase tracking-wider text-mist font-semibold">
            Category
            <select value={category} onChange={(e) => setCategory(e.target.value)} className="bg-panel border border-line rounded-[2px] px-3 py-2 text-sm text-bone focus:outline-none focus:ring-2 focus:ring-bone capitalize">
              {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-[11px] uppercase tracking-wider text-mist font-semibold">
            Website status
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value as StatusFilter)} className="bg-panel border border-line rounded-[2px] px-3 py-2 text-sm text-bone focus:outline-none focus:ring-2 focus:ring-bone">
              {STATUS_FILTERS.map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-[11px] uppercase tracking-wider text-mist font-semibold">
            Results
            <select value={limit} onChange={(e) => setLimit(Number(e.target.value))} className="bg-panel border border-line rounded-[2px] px-3 py-2 text-sm text-bone focus:outline-none focus:ring-2 focus:ring-bone">
              {[10, 25, 50, 100].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </label>
          <button type="submit" disabled={isLoading} className="px-5 py-2 rounded-[2px] bg-bone hover:bg-white disabled:opacity-50 text-sm font-medium text-void transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bone">
            {isLoading ? 'Searching…' : 'Search area'}
          </button>
        </form>

        {error && (
          <div className="mx-6 mt-4 text-red-400 text-sm bg-red-950/20 p-4 rounded-[2px] border border-red-900/50" role="alert">{error}</div>
        )}

        <div className="p-6 pt-4 flex flex-col lg:flex-row gap-4 lg:h-[calc(100%-190px)]">
          <aside className={`${mobileView === 'map' ? 'hidden' : 'block'} lg:block lg:w-96 shrink-0 overflow-y-auto space-y-2 pr-1 pl-fade-up`} aria-label="Search results">
            <p className="text-xs text-mist px-1">
              {isLoading ? 'Searching OpenStreetMap…' : `${filtered.length} result${filtered.length === 1 ? '' : 's'}`}
              {results.length - mappable.length > 0 && !isLoading && (
                <span> · {results.length - mappable.length} without map coordinates (list only)</span>
              )}
            </p>
            {!isLoading && filtered.length === 0 && (
              <div className="text-center py-10 border border-dashed border-line rounded-[2px]">
                <p className="text-sm text-fog font-medium">No businesses found</p>
                <p className="text-xs text-mist mt-1">Try another city, category, or website-status filter.</p>
              </div>
            )}
            {filtered.map((b) => {
              const key = businessKey(b);
              const isSel = selected && businessKey(selected) === key;
              const hasCoords = b.latitude != null && b.longitude != null;
              return (
                <button
                  key={key}
                  type="button"
                  onClick={() => selectBusiness(b)}
                  aria-pressed={!!isSel}
                  className={`w-full text-left border rounded-[2px] p-3.5 transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bone ${isSel ? 'border-bone/60 bg-bone/10 shadow-[0_0_24px_rgba(236,231,219,0.10)]' : 'border-line bg-panel/70 hover:border-mist'}`}
                >
                  <span className="flex justify-between items-start gap-2">
                    <span className="font-semibold text-bone break-words">{b.name}</span>
                    <WebsiteStatusBadge status={b.website_status} />
                  </span>
                  <span className="block text-xs text-mist capitalize mt-1">{b.category} · {b.city}</span>
                  <span className="block text-xs text-mist mt-0.5 break-words">{b.address || 'Address not specified'}</span>
                  {!hasCoords && <span className="block text-[11px] text-mist mt-1">Location not mapped</span>}
                </button>
              );
            })}
          </aside>

          <section className={`${mobileView === 'list' ? 'hidden' : 'block'} lg:block flex-1 min-h-[420px] relative rounded-[2px] overflow-hidden border border-line shadow-[0_0_60px_rgba(236,231,219,0.05)]`} aria-label="Business discovery map">
            {isLoading && (
              <div className="absolute inset-0 z-[500] bg-abyss/60 backdrop-blur-[2px] flex items-center justify-center pointer-events-none">
                <div className="text-center">
                  <div className="inline-block animate-spin w-7 h-7 border-2 border-mist border-t-bone rounded-full mb-2"></div>
                  <p className="text-sm text-bone-dim">Searching area…</p>
                </div>
              </div>
            )}
            <div ref={mapContainerRef} className="absolute inset-0 z-0 bg-panel" />
            {mapStatus === 'missing-key' && (
              <div className="absolute inset-0 z-[400] flex items-center justify-center p-6">
                <div className="pl-glass rounded-[2px] p-6 max-w-md text-center shadow-2xl">
                  <h2 className="font-semibold text-bone">Google Maps API key required</h2>
                  <p className="text-xs text-fog mt-2 leading-relaxed">
                    Set <code className="text-bone-dim">NEXT_PUBLIC_GOOGLE_MAPS_API_KEY</code> in{' '}
                    <code className="text-bone-dim">apps/web/.env.local</code> (see <code className="text-bone-dim">.env.example</code>),
                    enable the Maps JavaScript API, and restart the dev server. Search results still list normally.
                  </p>
                </div>
              </div>
            )}
            {mapStatus === 'error' && (
              <div className="absolute inset-x-3 bottom-3 z-[400] pl-glass rounded-[2px] px-4 py-3 text-xs text-red-300 shadow-2xl" role="alert">
                Google Maps could not be loaded — check the API key restrictions, Maps JavaScript API enablement, and billing in Google Cloud Console.
              </div>
            )}
            {mapStatus === 'loading' && (
              <div className="absolute inset-0 z-[400] flex items-center justify-center pointer-events-none">
                <p className="text-sm text-fog">Loading map…</p>
              </div>
            )}
            {selected && (
              <div className="absolute z-[500] bottom-3 left-3 right-3 sm:right-auto sm:max-w-sm pl-glass rounded-[2px] p-4 shadow-2xl pl-fade-up" role="region" aria-label="Selected business">
                <div className="flex justify-between items-start gap-3">
                  <div className="min-w-0">
                    <h2 className="font-semibold text-bone break-words">{selected.name}</h2>
                    <p className="text-xs text-fog capitalize mt-0.5">{selected.category} · {selected.city}</p>
                  </div>
                  <button type="button" onClick={() => setSelected(null)} aria-label="Close business details" className="text-fog hover:text-bone text-lg leading-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bone rounded px-1">×</button>
                </div>
                <p className="text-xs text-fog mt-2 break-words">{selected.address || 'Address not specified'}</p>
                <div className="mt-2"><WebsiteStatusBadge status={selected.website_status} /></div>
                {selected.phone && <p className="text-xs text-bone-dim mt-2">Phone: {selected.phone}</p>}
                {selected.website ? (
                  <a href={selected.website} target="_blank" rel="noopener noreferrer" className="text-xs text-bone hover:underline block truncate mt-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bone rounded">{selected.website}</a>
                ) : (
                  <p className="text-xs text-mist mt-1">No website listed in source data</p>
                )}
                {selected.latitude != null && selected.longitude != null && (
                  <p className="text-[11px] text-mist mt-1">
                    Coordinates: {selected.latitude.toFixed(5)}, {selected.longitude.toFixed(5)}
                  </p>
                )}
                <a
                  href={googleMapsSearchUrl(selected)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 mt-3 px-3 py-1.5 rounded-[2px] bg-line hover:bg-line-strong border border-line-strong text-xs font-medium text-bone transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bone"
                >
                  View on Google Maps <span aria-hidden="true">↗</span>
                </a>
                <div className="flex gap-2 mt-3">
                  <button
                    type="button"
                    onClick={handleSave}
                    disabled={saveState !== 'idle' || !!selectedLeadId}
                    className="px-3 py-1.5 rounded-[2px] bg-bone hover:bg-white disabled:opacity-60 text-void text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bone"
                  >
                    {selectedLeadId || saveState === 'saved' ? 'Saved as lead' : saveState === 'saving' ? 'Saving…' : 'Save lead'}
                  </button>
                  <button
                    type="button"
                    onClick={handleAudit}
                    disabled={!selectedLeadId || isAuditing}
                    title={selectedLeadId ? 'Run website audit for the saved lead' : 'Save the lead first, then audit'}
                    className="px-3 py-1.5 rounded-[2px] bg-line hover:bg-line-strong disabled:opacity-50 border border-line-strong text-bone text-xs transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-bone"
                  >
                    {isAuditing ? 'Auditing…' : 'Audit website'}
                  </button>
                </div>
                {audit && (
                  <div className="mt-3 pt-3 border-t border-line-strong/60 text-xs text-bone-dim space-y-0.5">
                    <p className="text-mist uppercase tracking-wider text-[10px] font-semibold">Latest audit · #{audit.id}</p>
                    <p>Status: {audit.status} · Reachable: {audit.is_reachable ? 'yes' : 'no'}{audit.http_status ? ` · HTTP ${audit.http_status}` : ''}</p>
                    {audit.page_title && <p className="truncate">Title: {audit.page_title}</p>}
                    <p className="text-mist">Scoring runs automatically after audit — see Saved Leads / Intelligence.</p>
                  </div>
                )}
              </div>
            )}
          </section>
        </div>

        <p className="px-6 pb-5 text-[11px] text-mist">
          Discovery data © OpenStreetMap contributors (ODbL) · Map © Google
        </p>
      </main>
    </div>
  );
}
