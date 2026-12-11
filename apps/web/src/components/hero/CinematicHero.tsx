"use client";

import Link from "next/link";
import { motion, useReducedMotion } from "framer-motion";
import { HeroCanvas } from "./HeroCanvas";

const PIPELINE = [
  { index: "01", label: "Discover" },
  { index: "02", label: "Audit" },
  { index: "03", label: "Score" },
  { index: "04", label: "Explain" },
] as const;

const container = {
  hidden: {},
  show: { transition: { staggerChildren: 0.11, delayChildren: 0.15 } },
};

const item = {
  hidden: { opacity: 0, y: 22 },
  show: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.85, ease: [0.22, 1, 0.36, 1] as const },
  },
};

export function CinematicHero() {
  const reduced = useReducedMotion();

  return (
    <section className="relative flex min-h-[92svh] flex-col justify-end overflow-hidden md:min-h-[100svh]">
      <HeroCanvas />

      <motion.div
        variants={container}
        initial={reduced ? "show" : "hidden"}
        animate="show"
        className="relative z-10 mx-auto w-full max-w-7xl px-5 pb-10 pt-32 sm:px-8 md:pb-14"
      >
        <motion.p variants={item} className="pl-eyebrow flex items-center gap-3">
          <span className="pl-pulse-dot inline-block h-1.5 w-1.5 rounded-full bg-bone" aria-hidden="true" />
          ProspectLens — Lead Intelligence over terrain
        </motion.p>

        <motion.h1
          variants={item}
          className="pl-display mt-6 max-w-4xl text-[13.5vw] uppercase text-bone sm:text-7xl lg:text-[6.5rem]"
        >
          Find the businesses
          <br />
          the internet{" "}
          <span className="pl-serif-accent normal-case text-bone-dim">forgot.</span>
        </motion.h1>

        <motion.p
          variants={item}
          className="mt-6 max-w-xl text-[15px] leading-relaxed text-fog"
        >
          ProspectLens surveys the local business landscape, audits what each
          business shows online, and scores the opportunity — every point
          explained, every claim tied to evidence.
        </motion.p>

        <motion.div variants={item} className="mt-9 flex flex-wrap items-center gap-3">
          <a href="#discover" className="pl-btn-primary">
            Begin discovery
            <span aria-hidden="true">↓</span>
          </a>
          <Link href="/map" className="pl-btn-ghost">
            View intelligence map
            <span aria-hidden="true">↗</span>
          </Link>
          <Link href="/intelligence" className="pl-btn-ghost hidden sm:inline-flex">
            Intelligence overview
          </Link>
        </motion.div>

        <motion.div
          variants={item}
          className="mt-14 border-t border-line/70 pt-5 md:mt-20"
        >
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
        </motion.div>
      </motion.div>
    </section>
  );
}
