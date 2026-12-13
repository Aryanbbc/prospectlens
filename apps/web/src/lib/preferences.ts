/**
 * Locally persisted user preferences (browser localStorage only — no backend).
 * Keys are namespaced; all accessors are safe during SSR (window-guarded)
 * and tolerate malformed stored values.
 */

export type MotionPreference = "auto" | "reduce" | "full";

export interface DiscoveryDefaults {
  city: string;
  category: string;
  limit: number;
}

const MOTION_KEY = "prospectlens.motion";
const DISCOVERY_KEY = "prospectlens.discovery-defaults";

export const DEFAULT_DISCOVERY_DEFAULTS: DiscoveryDefaults = {
  city: "Vijayawada, India",
  category: "cafe",
  limit: 50,
};

function readRaw(key: string): string | null {
  try {
    if (typeof window === "undefined") return null;
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeRaw(key: string, value: string | null): void {
  try {
    if (typeof window === "undefined") return;
    if (value === null) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, value);
  } catch {
    // Storage unavailable (private mode, quota) — preferences simply won't persist.
  }
}

/* ---------------- Motion ---------------- */

export function loadMotionPreference(): MotionPreference {
  const raw = readRaw(MOTION_KEY);
  return raw === "reduce" || raw === "full" ? raw : "auto";
}

export const MOTION_CHANGED_EVENT = "prospectlens:motion-changed";

export function saveMotionPreference(pref: MotionPreference): void {
  writeRaw(MOTION_KEY, pref === "auto" ? null : pref);
  applyMotionPreference();
  try {
    if (typeof window !== "undefined") {
      window.dispatchEvent(new Event(MOTION_CHANGED_EVENT));
    }
  } catch {
    // no-op
  }
}

export function systemPrefersReducedMotion(): boolean {
  try {
    return (
      typeof window !== "undefined" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  } catch {
    return false;
  }
}

/** Resolved motion state after applying the stored preference over the OS setting. */
export function isMotionReduced(): boolean {
  const pref = loadMotionPreference();
  if (pref === "reduce") return true;
  if (pref === "full") return false;
  return systemPrefersReducedMotion();
}

/**
 * Reflect the resolved preference on <html data-motion="reduce|full"> so CSS
 * can gate animations app-wide. Post-hydration only — never during SSR.
 */
export function applyMotionPreference(): void {
  try {
    if (typeof document === "undefined") return;
    document.documentElement.dataset.motion = isMotionReduced() ? "reduce" : "full";
  } catch {
    // no-op
  }
}

/* ---------------- Discovery defaults ----------------
   Account-specific: stored per Clerk user id so two accounts on the same
   browser never inherit each other's working defaults. Signed-out use
   falls back to an "anonymous" bucket (and reads the pre-auth legacy key
   once, read-only, so existing stored defaults are not lost). Motion
   preference above stays device-level by design — it is an OS-adjacent
   accessibility setting, and live synchronization depends on one value. */

function discoveryKey(userId?: string | null): string {
  return `${DISCOVERY_KEY}:${userId ?? "anonymous"}`;
}

function parseDiscoveryDefaults(raw: string | null): DiscoveryDefaults | null {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as Partial<DiscoveryDefaults>;
    const limit = Number(parsed.limit);
    return {
      city: typeof parsed.city === "string" && parsed.city.trim() ? parsed.city : DEFAULT_DISCOVERY_DEFAULTS.city,
      category:
        typeof parsed.category === "string" && parsed.category.trim()
          ? parsed.category
          : DEFAULT_DISCOVERY_DEFAULTS.category,
      limit: Number.isFinite(limit) ? Math.min(100, Math.max(1, Math.round(limit))) : DEFAULT_DISCOVERY_DEFAULTS.limit,
    };
  } catch {
    return null;
  }
}

export function loadDiscoveryDefaults(userId?: string | null): DiscoveryDefaults {
  return (
    parseDiscoveryDefaults(readRaw(discoveryKey(userId))) ??
    parseDiscoveryDefaults(readRaw(DISCOVERY_KEY)) ??
    { ...DEFAULT_DISCOVERY_DEFAULTS }
  );
}

export function saveDiscoveryDefaults(defaults: DiscoveryDefaults, userId?: string | null): void {
  writeRaw(discoveryKey(userId), JSON.stringify(defaults));
}

export function clearAllPreferences(userId?: string | null): void {
  writeRaw(MOTION_KEY, null);
  writeRaw(DISCOVERY_KEY, null);
  writeRaw(discoveryKey(userId), null);
  applyMotionPreference();
  try {
    if (typeof window !== "undefined") {
      window.dispatchEvent(new Event(MOTION_CHANGED_EVENT));
    }
  } catch {
    // no-op
  }
}
