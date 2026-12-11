import Link from "next/link";

export default function NotFound() {
  return (
    <main className="flex min-h-screen items-center justify-center px-5">
      <div className="pl-corners pl-surface max-w-md px-8 py-10 text-center">
        <p className="pl-eyebrow">404 — Off the map</p>
        <h1 className="pl-display mt-4 text-4xl uppercase text-bone">
          No signal <span className="pl-serif-accent normal-case text-bone-dim">here.</span>
        </h1>
        <p className="mt-4 text-sm leading-relaxed text-fog">
          The page you requested doesn&apos;t exist in this terrain. Return to
          surveyed ground:
        </p>
        <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
          <Link href="/" className="pl-btn-primary">
            Discover
          </Link>
          <Link href="/map" className="pl-btn-ghost">
            Intelligence map
          </Link>
        </div>
      </div>
    </main>
  );
}
