"use client";

import { useEffect, useMemo, useRef } from "react";
import { useFrame } from "@react-three/fiber";
import * as THREE from "three";

/**
 * Procedural topographic terrain for the cinematic hero.
 * Height is an analytic ridge field (no assets, no textures) so the
 * scene is fully self-contained and disposes cleanly with the canvas.
 * The canvas camera sits at [0, 6.2, 15] looking toward -z; terrain
 * is centred near [0, 0, -7].
 */

function terrainHeight(x: number, z: number): number {
  const ridge = Math.abs(Math.sin(x * 0.16 + Math.sin(z * 0.11) * 1.6));
  const dunes =
    Math.sin(x * 0.32) * Math.cos(z * 0.27) * 0.55 +
    Math.sin(x * 0.08 + 1.7) * Math.cos(z * 0.14) * 1.15;
  const peak = Math.exp(-((x - 6.5) ** 2 + (z + 3.5) ** 2) / 26) * 2.6;
  const peak2 = Math.exp(-((x + 9) ** 2 + (z - 5) ** 2) / 34) * 1.7;
  return (1 - ridge) * 0.9 + dunes * 0.5 + peak + peak2;
}

const PEAKS: Array<[number, number]> = [
  [6.5, -3.5],
  [-9, 5],
  [2.5, 6.5],
  [-4, -6],
  [11, 3],
];

interface TerrainSceneProps {
  segments: number;
  particleCount: number;
  reducedMotion: boolean;
}

export default function TerrainScene({
  segments,
  particleCount,
  reducedMotion,
}: TerrainSceneProps) {
  const pointsRef = useRef<THREE.Points>(null);

  const terrainGeometry = useMemo(() => {
    const geo = new THREE.PlaneGeometry(64, 44, segments, Math.max(24, Math.round(segments * 0.68)));
    geo.rotateX(-Math.PI / 2);
    const pos = geo.attributes.position as THREE.BufferAttribute;
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i);
      const z = pos.getZ(i);
      // Flatten toward the front edge so the headline sits on calm ground.
      const falloff = THREE.MathUtils.smoothstep(z, -6, 16);
      pos.setY(i, terrainHeight(x, z) * (0.25 + falloff * 0.75) - 1.4);
    }
    geo.computeVertexNormals();
    return geo;
  }, [segments]);

  const particleGeometry = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    const positions = new Float32Array(particleCount * 3);
    let seed = 42;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };
    for (let i = 0; i < particleCount; i++) {
      positions[i * 3] = (rand() - 0.5) * 52;
      positions[i * 3 + 1] = rand() * 7 + 0.4;
      positions[i * 3 + 2] = (rand() - 0.5) * 34 - 7;
    }
    geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    return geo;
  }, [particleCount]);

  // Geometries are passed to meshes as props, so R3F does not dispose them
  // automatically — release GPU buffers explicitly on unmount.
  useEffect(() => {
    return () => {
      terrainGeometry.dispose();
      particleGeometry.dispose();
    };
  }, [terrainGeometry, particleGeometry]);

  useFrame((state, delta) => {
    if (reducedMotion) return;
    const t = state.clock.elapsedTime;
    if (pointsRef.current) {
      pointsRef.current.rotation.y = t * 0.016;
      pointsRef.current.position.y = Math.sin(t * 0.18) * 0.18;
    }
    // Gentle camera parallax toward the pointer.
    const camera = state.camera;
    const targetX = state.pointer.x * 1.7;
    const targetY = 6.2 + state.pointer.y * 0.7 + Math.sin(t * 0.12) * 0.12;
    camera.position.x = THREE.MathUtils.damp(camera.position.x, targetX, 2.2, delta);
    camera.position.y = THREE.MathUtils.damp(camera.position.y, targetY, 2.2, delta);
    camera.lookAt(0, 0.2, -4);
  });

  return (
    <group>
      <fog attach="fog" args={["#030303", 16, 44]} />
      <ambientLight intensity={0.5} />
      <directionalLight position={[10, 14, 6]} intensity={1.15} color="#ece7db" />
      <directionalLight position={[-12, 6, -8]} intensity={0.25} color="#9c968a" />

      {/* Solid dark mass */}
      <mesh geometry={terrainGeometry} position={[0, 0, -7]}>
        <meshStandardMaterial color="#0b0b0b" roughness={0.95} metalness={0.05} />
      </mesh>
      {/* Contour wireframe skin */}
      <mesh geometry={terrainGeometry} position={[0, 0.012, -7]}>
        <meshBasicMaterial color="#ece7db" wireframe transparent opacity={0.055} />
      </mesh>

      {/* Prospect signals on the peaks */}
      {PEAKS.map(([x, z], i) => {
        const falloff = THREE.MathUtils.smoothstep(z, -6, 16);
        const y = terrainHeight(x, z) * (0.25 + falloff * 0.75) - 1.4;
        return (
          <mesh key={i} position={[x, y + 0.12, z - 7]}>
            <sphereGeometry args={[0.09, 12, 12]} />
            <meshBasicMaterial color="#ece7db" />
          </mesh>
        );
      })}

      {/* Drifting signal dust */}
      <points ref={pointsRef} geometry={particleGeometry}>
        <pointsMaterial
          color="#c9c3b4"
          size={0.05}
          transparent
          opacity={0.55}
          sizeAttenuation
          depthWrite={false}
        />
      </points>
    </group>
  );
}
