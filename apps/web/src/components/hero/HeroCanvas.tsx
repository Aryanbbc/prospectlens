"use client";

import { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import type { HeroGpuInfo } from "./HeroScene";

// three.js lives in this chunk only — fetched after idle + capability pass.
const HeroScene = dynamic(() => import("./HeroScene"), { ssr: false });

function detectCapability(): HeroGpuInfo | null {
  if (typeof window === "undefined") return null;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return null;

  const nav = navigator as Navigator & {
    deviceMemory?: number;
    connection?: { saveData?: boolean };
  };
  if (nav.connection?.saveData) return null;

  // WebGL probe — bail to the static topo poster if unsupported.
  try {
    const probe = document.createElement("canvas");
    const gl = probe.getContext("webgl2") || probe.getContext("webgl");
    if (!gl) return null;
    gl.getExtension("WEBGL_lose_context")?.loseContext();
  } catch {
    return null;
  }

  const cores = nav.hardwareConcurrency ?? 4;
  const memory = nav.deviceMemory ?? 8;
  const smallScreen = Math.min(window.innerWidth, window.innerHeight) < 500;
  const weak = cores <= 2 || memory <= 2 || smallScreen;

  return weak
    ? { segments: 48, particleCount: 180, dpr: [1, 1.25] }
    : { segments: 96, particleCount: 520, dpr: [1, 1.75] };
}

/**
 * Lazy WebGL hero layer (light shell — no three.js imports here).
 * Loads the 3D chunk only after first paint via requestIdleCallback,
 * pauses rendering while off-screen, and falls back to a static
 * topographic poster on reduced-motion / weak devices / no WebGL.
 */
export function HeroCanvas() {
  const wrapRef = useRef<HTMLDivElement>(null);
  const [gpu, setGpu] = useState<HeroGpuInfo | null>(null);
  const [visible, setVisible] = useState(true);
  const [ready, setReady] = useState(false);
  const [condensed, setCondensed] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const start = () => {
      if (!cancelled) setGpu(detectCapability());
    };
    const ric = window.requestIdleCallback;
    if (ric) {
      const id = ric(start, { timeout: 1200 });
      return () => {
        cancelled = true;
        window.cancelIdleCallback?.(id);
      };
    }
    const t = setTimeout(start, 250);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, []);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(
      (entries) => setVisible(entries[0]?.isIntersecting ?? true),
      { threshold: 0.02 }
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    const mq = window.matchMedia("(max-height: 540px), (max-width: 420px)");
    const update = () => setCondensed(mq.matches);
    update();
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, []);

  return (
    <div ref={wrapRef} className="pl-topo-bg absolute inset-0 overflow-hidden" aria-hidden="true">
      {gpu && (
        <div
          className={`absolute inset-0 transition-opacity duration-1000 ${ready ? "opacity-100" : "opacity-0"}`}
        >
          <HeroScene
            gpu={gpu}
            active={visible && !condensed}
            onReady={() => setReady(true)}
          />
        </div>
      )}
      {/* Blend the hero into the void above and below */}
      <div className="pointer-events-none absolute inset-x-0 top-0 h-28 bg-gradient-to-b from-void to-transparent" />
      <div className="pointer-events-none absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-void via-void/70 to-transparent" />
    </div>
  );
}
