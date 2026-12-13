"use client";

import { useState, useMemo, useEffect } from "react";
import { Sidebar } from "@/components/Sidebar";
import { SearchBar } from "@/components/SearchBar";
import { BusinessResults } from "@/components/BusinessResults";
import { CinematicHero } from "@/components/hero/CinematicHero";
import { useRouter } from "next/navigation";
import { useAuth } from "@clerk/nextjs";
import { searchBusinesses, AuthRequiredError } from "@/services/api";
import { Business } from "@/types/business";
import { loadDiscoveryDefaults } from "@/lib/preferences";

const STATUS_FILTERS = ["All", "Website listed", "No website listed"] as const;

export default function Home() {
  const [city, setCity] = useState("Vijayawada, India");
  const [category, setCategory] = useState("cafe");
  const [limit, setLimit] = useState(50);

  const { isLoaded, isSignedIn, userId } = useAuth();
  const router = useRouter();

  // Settings → discovery defaults (per-account, applied post-hydration).
  // Post-hydration load avoids SSR/client value mismatch on controlled inputs.
  /* eslint-disable react-hooks/set-state-in-effect -- preference load on auth ready */
  useEffect(() => {
    if (!isLoaded) return;
    const d = loadDiscoveryDefaults(userId);
    setCity(d.city);
    setCategory(d.category);
    setLimit(d.limit);
  }, [isLoaded, userId]);
  /* eslint-enable react-hooks/set-state-in-effect */
  const [results, setResults] = useState<Business[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Client-side filtering and sorting
  const [statusFilter, setStatusFilter] = useState<string>("All");
  const [searchFilter, setSearchFilter] = useState<string>("");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("asc");

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isLoaded) return;
    if (!isSignedIn) {
      router.push("/sign-in");
      return;
    }
    setIsLoading(true);
    setError(null);
    try {
      const data = await searchBusinesses(city, category, limit);
      setResults(data);
    } catch (err) {
      if (err instanceof AuthRequiredError) {
        router.push("/sign-in");
        return;
      }
      setError("Failed to fetch businesses. Please check your API connection.");
      setResults([]);
    } finally {
      setIsLoading(false);
    }
  };

  const filteredAndSortedResults = useMemo(() => {
    let items = [...results];

    if (statusFilter !== "All") {
      items = items.filter((b) => b.website_status === statusFilter);
    }

    if (searchFilter.trim()) {
      const q = searchFilter.toLowerCase();
      items = items.filter(
        (b) =>
          b.name.toLowerCase().includes(q) ||
          (b.address && b.address.toLowerCase().includes(q))
      );
    }

    items.sort((a, b) => {
      const comp = a.name.localeCompare(b.name);
      return sortOrder === "asc" ? comp : -comp;
    });

    return items;
  }, [results, statusFilter, searchFilter, sortOrder]);

  return (
    <div className="flex min-h-screen bg-void text-bone">
      <Sidebar activeTab="discover" />

      <main className="min-w-0 flex-1 pt-16 md:pt-0">
        <CinematicHero />

        <section id="discover" aria-label="Discover businesses" className="scroll-mt-20">
          <div className="mx-auto max-w-7xl px-5 py-12 sm:px-8 md:py-16">
            <div className="mb-8 flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="pl-eyebrow">02 — Discover</p>
                <h2 className="pl-display mt-3 text-3xl uppercase text-bone sm:text-4xl">
                  Survey the terrain
                </h2>
                <p className="mt-2 max-w-lg text-sm leading-relaxed text-fog">
                  Search by city and category. Results are live discovery data —
                  save a prospect, then audit and score it from Saved Leads.
                </p>
              </div>
              <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-mist">
                v0.1.0 · OpenStreetMap powered
              </span>
            </div>

            <div className="space-y-6">
              <SearchBar
                city={city}
                setCity={setCity}
                category={category}
                setCategory={setCategory}
                limit={limit}
                setLimit={setLimit}
                onSearch={handleSearch}
                isLoading={isLoading}
              />

              {error && (
                <div
                  className="flex items-center justify-between gap-4 border border-red-400/30 bg-red-400/[0.06] px-4 py-3 text-sm text-red-300"
                  role="alert"
                >
                  <span>{error}</span>
                  <button onClick={handleSearch} className="pl-btn-danger shrink-0 !py-1.5 text-xs">
                    Retry
                  </button>
                </div>
              )}

              {/* Controls bar: Filters & Sorting */}
              {results.length > 0 && (
                <div className="pl-surface flex flex-col items-start justify-between gap-4 rounded-[2px] p-4 md:flex-row md:items-center">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="pl-eyebrow mr-1">Status</span>
                    {STATUS_FILTERS.map((status) => (
                      <button
                        key={status}
                        type="button"
                        data-active={statusFilter === status}
                        onClick={() => setStatusFilter(status)}
                        className="pl-chip"
                        aria-pressed={statusFilter === status}
                      >
                        {status}
                      </button>
                    ))}
                  </div>

                  <div className="flex w-full flex-wrap items-center gap-3 md:w-auto">
                    <input
                      type="text"
                      aria-label="Filter results by name or address"
                      placeholder="Filter results…"
                      value={searchFilter}
                      onChange={(e) => setSearchFilter(e.target.value)}
                      className="pl-input !w-full md:!w-44"
                    />
                    <select
                      aria-label="Sort results by name"
                      value={sortOrder}
                      onChange={(e) => setSortOrder(e.target.value as "asc" | "desc")}
                      className="pl-input !w-auto"
                    >
                      <option value="asc">Name (A-Z)</option>
                      <option value="desc">Name (Z-A)</option>
                    </select>
                  </div>
                </div>
              )}

              {!isLoading && results.length > 0 && (
                <div className="flex flex-wrap items-center justify-between gap-2 font-mono text-[10px] uppercase tracking-[0.18em] text-mist">
                  <span>
                    Showing {filteredAndSortedResults.length} of {results.length} businesses
                  </span>
                  <span>Data © OpenStreetMap contributors (ODbL)</span>
                </div>
              )}

              {isLoading ? (
                <div className="pl-surface-flat rounded-[2px] px-6 py-20 text-center">
                  <div className="pl-spinner mb-4" aria-hidden="true" />
                  <p className="text-sm text-fog">Surveying discovery services…</p>
                </div>
              ) : (
                <BusinessResults businesses={filteredAndSortedResults} />
              )}
            </div>
          </div>
        </section>

        <footer className="border-t border-line-soft">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-5 py-6 sm:px-8">
            <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-mist">
              ProspectLens — surveyed with evidence
            </p>
            <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-mist">
              Discovery © OpenStreetMap contributors
            </p>
          </div>
        </footer>
      </main>
    </div>
  );
}
