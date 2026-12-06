import React from 'react';

interface SearchBarProps {
  city: string;
  setCity: (c: string) => void;
  category: string;
  setCategory: (cat: string) => void;
  limit: number;
  setLimit: (l: number) => void;
  onSearch: (e: React.FormEvent) => void;
  isLoading: boolean;
}

const CATEGORIES = [
  'restaurant',
  'cafe',
  'dentist',
  'gym',
  'salon',
  'hotel',
  'pharmacy',
  'supermarket',
];

export const SearchBar = ({
  city,
  setCity,
  category,
  setCategory,
  limit,
  setLimit,
  onSearch,
  isLoading,
}: SearchBarProps) => {
  return (
    <form onSubmit={onSearch} className="flex flex-col md:flex-row gap-4 bg-zinc-900 border border-zinc-800 p-4 rounded-lg">
      <div className="flex-1">
        <label className="block text-xs font-medium text-zinc-400 mb-1">City / Location</label>
        <input
          type="text"
          value={city}
          onChange={(e) => setCity(e.target.value)}
          placeholder="e.g., Vijayawada, India"
          className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-zinc-100 text-sm focus:outline-none focus:border-zinc-700"
          required
        />
      </div>

      <div className="flex-1">
        <label className="block text-xs font-medium text-zinc-400 mb-1">Category</label>
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-zinc-100 text-sm focus:outline-none focus:border-zinc-700 capitalize"
        >
          {CATEGORIES.map((cat) => (
            <option key={cat} value={cat} className="capitalize">
              {cat}
            </option>
          ))}
        </select>
      </div>

      <div className="w-28">
        <label className="block text-xs font-medium text-zinc-400 mb-1">Limit</label>
        <input
          type="number"
          min={1}
          max={100}
          value={limit}
          onChange={(e) => setLimit(Number(e.target.value))}
          className="w-full bg-zinc-950 border border-zinc-800 rounded px-3 py-2 text-zinc-100 text-sm focus:outline-none focus:border-zinc-700"
        />
      </div>

      <div className="flex items-end">
        <button
          type="submit"
          disabled={isLoading}
          className="w-full md:w-auto bg-zinc-100 text-zinc-950 font-medium px-5 py-2 rounded text-sm hover:bg-zinc-200 transition-colors disabled:opacity-50"
        >
          {isLoading ? 'Searching...' : 'Search'}
        </button>
      </div>
    </form>
  );
};
