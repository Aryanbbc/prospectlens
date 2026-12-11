"use client";

import { useEffect } from "react";
import { MOTION_CHANGED_EVENT, applyMotionPreference } from "@/lib/preferences";

/**
 * Applies the stored motion preference to <html data-motion> after mount
 * and keeps it in sync with OS changes and other tabs. Renders nothing;
 * dataset is set post-hydration so SSR markup never mismatches.
 */
export function MotionPreferenceApplier() {
  useEffect(() => {
    applyMotionPreference();
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = () => applyMotionPreference();
    const onStorage = (e: StorageEvent) => {
      if (e.key === null || e.key.startsWith("prospectlens.")) applyMotionPreference();
    };
    mq.addEventListener("change", onChange);
    window.addEventListener(MOTION_CHANGED_EVENT, onChange);
    window.addEventListener("storage", onStorage);
    return () => {
      mq.removeEventListener("change", onChange);
      window.removeEventListener(MOTION_CHANGED_EVENT, onChange);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  return null;
}
