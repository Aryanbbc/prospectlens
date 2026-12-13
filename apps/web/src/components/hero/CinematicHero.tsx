"use client";

import type { CSSProperties } from "react";
import Link from "next/link";
import { useAuth } from "@clerk/nextjs";
import { HeroCanvas } from "./HeroCanvas";

const PIPELINE = [
  { index: "01", label: "Discover" },
  { index: "02", label: "Audit" },
  { index: "03", label: "Score" },
  { index: "04", label: "Explain" },
] as const;

/**
 * Hero content is server-rendered in its final, visible state. Entrance
 * motion is a CSS enhancement (.pl-rise, staggered via --rise-delay) that
 * is disabled wholesale under reduced motion (OS media query or the
 * Settings app-level preference) — so SSR and first client paint always
 * agree, and the content is visible even if JavaScript never runs.
 */
export function CinematicHero() {
  const { isLoaded, isSignedIn } = useAuth();
  const signedOut = isLoaded && !isSignedIn;
  const rise = (delayMs: number): CSSProperties =>
    ({ "--rise-delay": `${delayMs}ms` }) as CSSProperties;

  return (
    <section className="relative flex min-h-[92svh] flex-col justify-end overflow-hidden md:min-h-[100svh]">
      <HeroCanvas />

      <div className="relative z-10 mx-auto w-full max-w-7xl px-5 pb-10 pt-32 sm:px-8 md:pb-14">
        <p className="pl-eyebrow pl-rise flex items-center gap-3" style={rise(150)}>
          <span className="pl-pulse-dot inline-block h-1.5 w-1.5 rounded-full bg-bone" aria-hidden="true" />
          ProspectLens — Lead Intelligence over terrain
        </p>

        <h1
          className="pl-display pl-rise mt-6 max-w-4xl text-[13.5vw] uppercase text-bone sm:text-7xl lg:text-[6.5rem]"
          style={rise(260)}
        >
          Find the businesses
          <br />
          the internet{" "}
          <span className="pl-serif-accent normal-case text-bone-dim">forgot.</span>
        </h1>

        <p className="pl-rise mt-6 max-w-xl text-[15px] leading-relaxed text-fog" style={rise(370)}>
          ProspectLens surveys the local business landscape, audits what each
          business shows online, and scores the opportunity — every point
          explained, every claim tied to evidence.
        </p>

        <div className="pl-rise mt-9 flex flex-wrap items-center gap-3" style={rise(480)}>
          {signedOut ? (
            <Link href="/sign-in" className="pl-btn-primary">
              Begin discovery
              <span aria-hidden="true">↓</span>
            </Link>
          ) : (
            <a href="#discover" className="pl-btn-primary">
              Begin discovery
              <span aria-hidden="true">↓</span>
            </a>
          )}
          <Link href="/map" className="pl-btn-ghost">
            View intelligence map
            <span aria-hidden="true">↗</span>
          </Link>
          <Link href="/intelligence" className="pl-btn-ghost hidden sm:inline-flex">
            Intelligence overview
          </Link>
        </div>

        <div className="pl-rise mt-14 border-t border-line/70 pt-5 md:mt-20" style={rise(590)}>
          <dl className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            {PIPELINE.map((step) => (
              <div key={step.index} className="flex items-baseline gap-3">
                <dt className="sr-only">{step.label}</dt>
                <dd className="flex items-baseline gap-2.5">
                  <span className="font-mono text-[11px] text-mist">{step.index}</span>
                  <span className="font-mono text-[11px] uppercase tracking-[0.22em] text-bone-dim">
                    {step.label}
                  </span>
                </dd>
              </div>
            ))}
          </dl>
          <p className="mt-5 hidden font-mono text-[10px] tracking-[0.18em] text-mist md:block">
            16.5062° N — 80.6480° E · SURVEYED WITH EVIDENCE, SCORED WITHOUT GUESSWORK
          </p>
        </div>
      </div>
    </section>
  );
}
