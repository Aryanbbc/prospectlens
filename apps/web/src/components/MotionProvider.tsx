"use client";

import { useEffect, useState, type ReactNode } from "react";
import { MotionConfig } from "framer-motion";
import {
  MOTION_CHANGED_EVENT,
  isMotionReduced,
  loadMotionPreference,
} from "@/lib/preferences";

/**
 * Feeds framer-motion the resolved motion preference:
 * - "user" (default, matches SSR/Post-hydration first paint): framer honors
 *   the OS prefers-reduced-motion setting.
 * - "always": app-level Reduce choice (Settings) disables transform/layout
 *   animation in framer components too (e.g. the mobile drawer).
 * MotionConfig renders no DOM, so switching post-mount cannot mismatch SSR.
 */
export function MotionProvider({ children }: { children: ReactNode }) {
  const [reducedMode, setReducedMode] = useState<"user" | "always" | "never">("user");

  useEffect(() => {
    const update = () =>
      setReducedMode(
        loadMotionPreference() === "full"
          ? "never"
          : isMotionReduced()
            ? "always"
            : "user",
      );
    update();
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onStorage = (e: StorageEvent) => {
      if (e.key === null || e.key.startsWith("prospectlens.")) update();
    };
    mq.addEventListener("change", update);
    window.addEventListener(MOTION_CHANGED_EVENT, update);
    window.addEventListener("storage", onStorage);
    return () => {
      mq.removeEventListener("change", update);
      window.removeEventListener(MOTION_CHANGED_EVENT, update);
      window.removeEventListener("storage", onStorage);
    };
  }, []);

  return <MotionConfig reducedMotion={reducedMode}>{children}</MotionConfig>;
}
