"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Sidebar } from "@/components/Sidebar";
import { BUSINESS_CATEGORIES } from "@/components/SearchBar";
import {
  loadMotionPreference,
  saveMotionPreference,
  loadDiscoveryDefaults,
  saveDiscoveryDefaults,
  clearAllPreferences,
  systemPrefersReducedMotion,
  type MotionPreference,
} from "@/lib/preferences";
import { useAuth } from "@clerk/nextjs";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000";
const HAS_MAPS_KEY = Boolean(process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY);
const MAP_ID_VALUE = process.env.NEXT_PUBLIC_GOOGLE_MAP_ID || "";
const HAS_CUSTOM_MAP_ID = Boolean(MAP_ID_VALUE) && MAP_ID_VALUE !== "DEMO_MAP_ID";

const MOTION_OPTIONS: Array<{ value: MotionPreference; label: string; hint: string }> = [
  { value: "auto", label: "Follow system", hint: "Matches your operating-system motion setting." },
  { value: "reduce", label: "Reduce motion", hint: "Minimal animation; disables the 3D hero terrain." },
  { value: "full", label: "Full motion", hint: "Always animate, even if the system prefers reduced motion." },
];

type ConnState =
  | { kind: "idle" }
  | { kind: "checking" }
  | { kind: "ok"; latencyMs: number }
  | { kind: "error"; detail: string };

function Section({
  eyebrow,
  title,
  children,
}: {
  eyebrow: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section className="pl-surface rounded-[2px] p-5 sm:p-6" aria-labelledby={`settings-${eyebrow}`}>
      <p className="pl-eyebrow">{eyebrow}</p>
      <h3 id={`settings-${eyebrow}`} className="mt-2 text-base font-semibold text-bone">
        {title}
      </h3>
      <div className="mt-5">{children}</div>
    </section>
  );
}

function StatusRow({ label, value, tone = "text-bone-dim" }: { label: string; value: string; tone?: string }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line-soft py-2.5 last:border-b-0">
      <span className="pl-label !mb-0">{label}</span>
      <span className={`font-mono text-xs ${tone}`}>{value}</span>
    </div>
  );
}

export default function SettingsPage() {
  const [motion, setMotion] = useState<MotionPreference>("auto");
  const [systemReduced, setSystemReduced] = useState(false);
  const [city, setCity] = useState("Vijayawada, India");
  const [category, setCategory] = useState("cafe");
  const [limitText, setLimitText] = useState("50");
  const [savedFlash, setSavedFlash] = useState("");
  const [conn, setConn] = useState<ConnState>({ kind: "idle" });
  const flashTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const flash = useCallback((msg: string) => {
    setSavedFlash(msg);
    if (flashTimer.current) clearTimeout(flashTimer.current);
    flashTimer.current = setTimeout(() => setSavedFlash(""), 2600);
  }, []);

  // One-time post-hydration load of persisted preferences (avoids SSR mismatch).
  /* eslint-disable react-hooks/set-state-in-effect -- one-time preference load */
  const { isLoaded, userId } = useAuth();

  useEffect(() => {
    setMotion(loadMotionPreference());
    setSystemReduced(systemPrefersReducedMotion());
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = () => setSystemReduced(mq.matches);
    mq.addEventListener("change", onChange);
    return () => {
      mq.removeEventListener("change", onChange);
      if (flashTimer.current) clearTimeout(flashTimer.current);
    };
  }, []);
  /* eslint-enable react-hooks/set-state-in-effect */

  // Discovery defaults are per-account: load once auth identity is known.
  /* eslint-disable react-hooks/set-state-in-effect -- preference load on auth ready */
  useEffect(() => {
    if (!isLoaded) return;
    const d = loadDiscoveryDefaults(userId);
    setCity(d.city);
    setCategory(d.category);
    setLimitText(String(d.limit));
  }, [isLoaded, userId]);
  /* eslint-enable react-hooks/set-state-in-effect */

  const resolvedLabel =
    motion === "reduce"
      ? "Reduced — your choice"
      : motion === "full"
        ? "Full — your choice"
        : systemReduced
          ? "Reduced — system preference"
          : "Full — system preference";

  const handleMotion = (value: MotionPreference) => {
    setMotion(value);
    saveMotionPreference(value);
    flash("Motion preference saved to this browser.");
  };

  const persistDefaults = (next: { city: string; category: string; limitText: string }) => {
    const limit = Number(next.limitText);
    if (!Number.isFinite(limit)) return;
    saveDiscoveryDefaults(
      {
        city: next.city.trim() || "Vijayawada, India",
        category: next.category,
        limit: Math.min(100, Math.max(1, Math.round(limit))),
      },
      userId,
    );
    flash("Discovery defaults saved — applied on Discover and Map.");
  };

  const handleCity = (v: string) => {
    setCity(v);
    persistDefaults({ city: v, category, limitText });
  };
  const handleCategory = (v: string) => {
    setCategory(v);
    persistDefaults({ city, category: v, limitText });
  };
  const handleLimit = (v: string) => {
    setLimitText(v);
    persistDefaults({ city, category, limitText: v });
  };

  const handleReset = () => {
    clearAllPreferences(userId);
    setMotion("auto");
    setCity("Vijayawada, India");
    setCategory("cafe");
    setLimitText("50");
    flash("Preferences reset to defaults.");
  };

  const checkConnection = async () => {
    setConn({ kind: "checking" });
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 6000);
    const started = performance.now();
    try {
      const res = await fetch(`${API_BASE_URL}/health`, { signal: controller.signal });
      const latencyMs = Math.round(performance.now() - started);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setConn({ kind: "ok", latencyMs });
    } catch (err) {
      const detail =
        err instanceof DOMException && err.name === "AbortError"
          ? "Timed out after 6s — is the backend running?"
          : err instanceof Error && err.message.startsWith("HTTP ")
            ? `Backend responded with ${err.message}.`
            : "Could not reach the backend — check it is running and CORS allows this origin.";
      setConn({ kind: "error", detail });
    } finally {
      clearTimeout(timer);
    }
  };

  return (
    <div className="flex h-screen bg-void text-bone">
      <Sidebar activeTab="settings" />

      <main className="flex-1 overflow-y-auto pt-16 md:pt-0">
        <header className="flex flex-wrap items-end justify-between gap-4 border-b border-line px-6 py-6">
          <div>
            <p className="pl-eyebrow">05 — Preferences</p>
            <h2 className="pl-display mt-2 text-2xl uppercase text-bone">Settings</h2>
            <p className="mt-1 max-w-xl text-xs leading-relaxed text-mist">
              Preferences are stored only in this browser. Nothing here is sent to the backend,
              and no API keys are ever shown.
            </p>
          </div>
          <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-fog" aria-live="polite">
            {savedFlash || " "}
          </p>
        </header>

        <div className="max-w-3xl space-y-6 p-6">
          <Section eyebrow="Motion" title="Motion & animation">
            <div className="flex flex-wrap gap-2" role="group" aria-label="Motion preference">
              {MOTION_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  data-active={motion === opt.value}
                  aria-pressed={motion === opt.value}
                  onClick={() => handleMotion(opt.value)}
                  className="pl-chip"
                >
                  {opt.label}
                </button>
              ))}
            </div>
            <p className="mt-3 text-[13px] leading-relaxed text-fog">
              {MOTION_OPTIONS.find((o) => o.value === motion)?.hint}
            </p>
            <p className="mt-2 font-mono text-[11px] uppercase tracking-[0.16em] text-mist">
              Effective now: <span className="text-bone-dim">{resolvedLabel}</span>
            </p>
          </Section>

          <Section eyebrow="Discovery" title="Discovery defaults">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-[1fr_1fr_7rem]">
              <div>
                <label htmlFor="settings-city" className="pl-label">Default city / location</label>
                <input
                  id="settings-city"
                  type="text"
                  value={city}
                  onChange={(e) => handleCity(e.target.value)}
                  className="pl-input"
                  placeholder="e.g., Vijayawada, India"
                />
              </div>
              <div>
                <label htmlFor="settings-category" className="pl-label">Default category</label>
                <select
                  id="settings-category"
                  value={category}
                  onChange={(e) => handleCategory(e.target.value)}
                  className="pl-input capitalize"
                >
                  {BUSINESS_CATEGORIES.map((c) => (
                    <option key={c} value={c} className="capitalize">
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="settings-limit" className="pl-label">Limit (1–100)</label>
                <input
                  id="settings-limit"
                  type="number"
                  min={1}
                  max={100}
                  value={limitText}
                  onChange={(e) => handleLimit(e.target.value)}
                  className="pl-input"
                />
              </div>
            </div>
            <p className="mt-3 text-[13px] leading-relaxed text-fog">
              Pre-fills the Discover and Intelligence Map searches when they open. It never runs a
              search by itself.
            </p>
          </Section>

          <Section eyebrow="Map" title="Google Maps configuration">
            <StatusRow label="API key" value={HAS_MAPS_KEY ? "Configured" : "Missing"} tone={HAS_MAPS_KEY ? "text-bone" : "text-amber-200"} />
            <StatusRow label="Cloud Map ID" value={HAS_CUSTOM_MAP_ID ? "Custom configured" : "Default (DEMO_MAP_ID)"} />
            <p className="mt-3 text-[13px] leading-relaxed text-fog">
              {HAS_MAPS_KEY
                ? "A browser key is present in this build, so the map can load. Key values are never displayed."
                : "No key is present in this build — the map shows setup guidance while search and lists keep working. See docs/SETUP.md for key restrictions (Maps JavaScript API only, this site's referrers)."}
            </p>
          </Section>

          <Section eyebrow="Backend" title="API connection">
            <StatusRow label="API base URL" value={API_BASE_URL} />
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={checkConnection}
                disabled={conn.kind === "checking"}
                className="pl-btn-ghost"
              >
                {conn.kind === "checking" ? "Checking…" : "Check connection"}
              </button>
              <p className="text-[13px] leading-relaxed" aria-live="polite">
                {conn.kind === "ok" && <span className="text-bone">Connected — /health responded in {conn.latencyMs} ms.</span>}
                {conn.kind === "error" && <span className="text-red-300">{conn.detail}</span>}
                {conn.kind === "idle" && <span className="text-mist">Not checked yet this session.</span>}
                {conn.kind === "checking" && <span className="text-fog">Checking…</span>}
              </p>
            </div>
          </Section>

          <Section eyebrow="About" title="Application & data sources">
            <StatusRow label="Application" value="ProspectLens v0.1.0" />
            <StatusRow label="Business discovery data" value="OpenStreetMap contributors (ODbL)" />
            <StatusRow label="Basemap" value="Google Maps" />
            <StatusRow label="Opportunity scoring" value="Explainable engine — see Intelligence" />
            <StatusRow label="Preference storage" value="This browser only (localStorage)" />
            <div className="mt-5">
              <button type="button" onClick={handleReset} className="pl-btn-ghost">
                Reset all preferences
              </button>
            </div>
          </Section>
        </div>
      </main>
    </div>
  );
}
