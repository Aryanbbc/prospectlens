"use client";

import { useState, useMemo } from 'react';
import { Sidebar } from '@/components/Sidebar';
import { SearchBar } from '@/components/SearchBar';
import { BusinessResults } from '@/components/BusinessResults';
import { searchBusinesses } from '@/services/api';
import { Business } from '@/types/business';

export default function Home() {
  const [activeTab, setActiveTab] = useState('discover');
  const [city, setCity] = useState('Vijayawada, India');
  const [category, setCategory] = useState('cafe');
  const [limit, setLimit] = useState(50);
  const [results, setResults] = useState<Business[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Client-side filtering and sorting
  const [statusFilter, setStatusFilter] = useState<string>('All');
  const [searchFilter, setSearchFilter] = useState<string>('');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('asc');

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setError(null);
    try {
      const data = await searchBusinesses(city, category, limit);
      setResults(data);
    } catch {
      setError('Failed to fetch businesses. Please check your API connection.');
      setResults([]);
    } finally {
      setIsLoading(false);
    }
  };

  const filteredAndSortedResults = useMemo(() => {
    let items = [...results];

    if (statusFilter !== 'All') {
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
      return sortOrder === 'asc' ? comp : -comp;
    });

    return items;
  }, [results, statusFilter, searchFilter, sortOrder]);

  return (
    <div className="flex h-screen bg-zinc-950 text-zinc-100">
      <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} />
      
      <main className="flex-1 overflow-y-auto">
        <header className="border-b border-zinc-800 p-6 flex justify-between items-center">
          <h2 className="text-xl font-semibold capitalize">{activeTab}</h2>
          <span className="text-xs text-zinc-500">v0.1.0 • OpenStreetMap Powered</span>
        </header>

        <div className="p-6">
          {activeTab === 'discover' ? (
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
                <div className="text-red-400 text-sm bg-red-950/20 p-4 rounded-lg border border-red-900/50 flex justify-between items-center">
                  <span>{error}</span>
                  <button
                    onClick={handleSearch}
                    className="text-xs text-zinc-200 bg-red-900/40 hover:bg-red-900/60 px-3 py-1.5 rounded transition"
                  >
                    Retry
                  </button>
                </div>
              )}

              {/* Controls bar: Filters & Sorting */}
              {results.length > 0 && (
                <div className="flex flex-col md:flex-row gap-4 items-start md:items-center justify-between bg-zinc-900/50 border border-zinc-800/80 p-4 rounded-lg">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs text-zinc-400 mr-1">Status:</span>
                    {['All', 'Website listed', 'No website listed'].map((status) => (
                      <button
                        key={status}
                        onClick={() => setStatusFilter(status)}
                        className={`text-xs px-3 py-1.5 rounded-full border transition ${
                          statusFilter === status
                            ? 'bg-zinc-800 text-zinc-100 border-zinc-600'
                            : 'text-zinc-400 border-zinc-800 hover:border-zinc-700'
                        }`}
                      >
                        {status}
                      </button>
                    ))}
                  </div>

                  <div className="flex flex-wrap items-center gap-3 w-full md:w-auto">
                    <input
                      type="text"
                      placeholder="Filter results..."
                      value={searchFilter}
                      onChange={(e) => setSearchFilter(e.target.value)}
                      className="bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs text-zinc-200 focus:outline-none focus:border-zinc-700 w-full md:w-44"
                    />

                    <select
                      value={sortOrder}
                      onChange={(e) => setSortOrder(e.target.value as 'asc' | 'desc')}
                      className="bg-zinc-950 border border-zinc-800 rounded px-3 py-1.5 text-xs text-zinc-300 focus:outline-none focus:border-zinc-700"
                    >
                      <option value="asc">Name (A-Z)</option>
                      <option value="desc">Name (Z-A)</option>
                    </select>
                  </div>
                </div>
              )}

              {/* Result counter */}
              {!isLoading && results.length > 0 && (
                <div className="flex justify-between items-center text-xs text-zinc-400">
                  <span>
                    Showing {filteredAndSortedResults.length} of {results.length} total businesses
                  </span>
                  <span>Data: OpenStreetMap Contributors (ODbL)</span>
                </div>
              )}

              {isLoading ? (
                <div className="text-center py-16 border border-zinc-800/60 rounded-lg">
                  <div className="inline-block animate-spin w-6 h-6 border-2 border-zinc-500 border-t-zinc-200 rounded-full mb-2"></div>
                  <p className="text-sm text-zinc-400">Querying OpenStreetMap discovery services...</p>
                </div>
              ) : (
                <BusinessResults businesses={filteredAndSortedResults} />
              )}
            </div>
          ) : (
            <div className="text-zinc-500 text-center py-20 border border-zinc-800/60 rounded-lg">
              <p className="text-lg font-medium text-zinc-400 capitalize">{activeTab}</p>
              <p className="text-sm text-zinc-600 mt-1">This feature is planned for subsequent phases.</p>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
