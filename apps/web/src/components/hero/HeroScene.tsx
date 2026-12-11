"use client";

import { Canvas } from "@react-three/fiber";
import TerrainScene from "./TerrainScene";

export interface HeroGpuInfo {
  segments: number;
  particleCount: number;
  dpr: [number, number];
}

interface HeroSceneProps {
  gpu: HeroGpuInfo;
  active: boolean;
  onReady: () => void;
}

/**
 * The actual WebGL canvas. Kept in its own chunk (loaded via
 * next/dynamic by HeroCanvas after idle + capability checks) so
 * three.js never blocks first paint or the initial bundle.
 */
export default function HeroScene({ gpu, active, onReady }: HeroSceneProps) {
  return (
    <Canvas
      dpr={gpu.dpr}
      camera={{ position: [0, 6.2, 15], fov: 42, near: 0.1, far: 80 }}
      gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      frameloop={active ? "always" : "demand"}
      onCreated={onReady}
      style={{ background: "transparent" }}
    >
      <TerrainScene
        segments={gpu.segments}
        particleCount={gpu.particleCount}
        reducedMotion={false}
      />
    </Canvas>
  );
}
