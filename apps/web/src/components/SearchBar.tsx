import React from "react";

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

export const BUSINESS_CATEGORIES = [
  "restaurant",
  "cafe",
  "dentist",
  "gym",
  "salon",
  "hotel",
  "pharmacy",
  "supermarket",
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
    <form
      onSubmit={onSearch}
      className="pl-corners pl-surface grid grid-cols-1 gap-4 p-5 md:grid-cols-[1fr_1fr_7rem_auto]"
    >
      <div>
        <label htmlFor="discover-city" className="pl-label">City / location</label>
        <input
          id="discover-city"
          type="text"
          value={city}
          onChange={(e) => setCity(e.target.value)}
          placeholder="e.g., Vijayawada, India"
          className="pl-input"
          required
        />
      </div>

      <div>
        <label htmlFor="discover-category" className="pl-label">Category</label>
        <select
          id="discover-category"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="pl-input capitalize"
        >
          {BUSINESS_CATEGORIES.map((cat) => (
            <option key={cat} value={cat} className="capitalize">
              {cat}
            </option>
          ))}
        </select>
      </div>

      <div>
        <label htmlFor="discover-limit" className="pl-label">Limit</label>
        <input
          id="discover-limit"
          type="number"
          min={1}
          max={100}
          value={limit}
          onChange={(e) => setLimit(Number(e.target.value))}
          className="pl-input"
        />
      </div>

      <div className="flex items-end">
        <button type="submit" disabled={isLoading} className="pl-btn-primary w-full md:w-auto">
          {isLoading ? "Surveying…" : "Survey area"}
          {!isLoading && <span aria-hidden="true">→</span>}
        </button>
      </div>
    </form>
  );
};
