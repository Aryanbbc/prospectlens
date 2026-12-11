"use client";

import { useEffect, useRef, useState } from "react";
import dynamic from "next/dynamic";
import type { HeroGpuInfo } from "./HeroScene";
import { MOTION_CHANGED_EVENT, isMotionReduced } from "@/lib/preferences";

// three.js lives in this chunk only — fetched after idle + capability pass.
const HeroScene = dynamic(() => import("./HeroScene"), { ssr: false });

function detectCapability(): HeroGpuInfo | null {
  if (typeof window === "undefined") return null;
  // Honors both the OS preference and the in-app Settings motion choice.
  if (isMotionReduced()) return null;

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
  const gpuRef = useRef<HeroGpuInfo | null>(null);
  const pendingRef = useRef<{ id: number; idle: boolean } | null>(null);

  // Reactive capability lifecycle: mount the scene only when motion is
  // allowed (idle-gated, as before), and unmount it the moment the
  // effective preference flips to reduced — via same-tab custom event,
  // cross-tab storage event, or an OS preference change. Unmounting
  // HeroScene lets R3F dispose the renderer and TerrainScene dispose
  // its geometries; the static topo poster underneath always remains.
  useEffect(() => {
    let cancelled = false;

    const clearPending = () => {
      const p = pendingRef.current;
      if (!p) return;
      pendingRef.current = null;
      if (p.idle) window.cancelIdleCallback?.(p.id);
      else clearTimeout(p.id);
    };

    const scheduleDetect = () => {
      if (gpuRef.current || pendingRef.current) return;
      const start = () => {
        pendingRef.current = null;
        if (cancelled) return;
        // Re-checked here: preference may have flipped since scheduling.
        const caps = detectCapability();
        gpuRef.current = caps;
        setGpu(caps);
      };
      const ric = window.requestIdleCallback;
      if (ric) {
        pendingRef.current = { id: ric(start, { timeout: 1200 }), idle: true };
      } else {
        pendingRef.current = { id: window.setTimeout(start, 250), idle: false };
      }
    };

    const evaluate = () => {
      if (isMotionReduced()) {
        clearPending();
        if (gpuRef.current) {
          gpuRef.current = null;
          setGpu(null);
          setReady(false);
        }
        return;
      }
      scheduleDetect();
    };

    scheduleDetect();

    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onStorage = (e: StorageEvent) => {
      if (e.key === null || e.key.startsWith("prospectlens.")) evaluate();
    };
    mq.addEventListener("change", evaluate);
    window.addEventListener(MOTION_CHANGED_EVENT, evaluate);
    window.addEventListener("storage", onStorage);
    return () => {
      cancelled = true;
      clearPending();
      mq.removeEventListener("change", evaluate);
      window.removeEventListener(MOTION_CHANGED_EVENT, evaluate);
      window.removeEventListener("storage", onStorage);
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
