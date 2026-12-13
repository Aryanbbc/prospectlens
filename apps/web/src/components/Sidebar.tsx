"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AnimatePresence, motion } from "framer-motion";
import { Show, UserButton } from "@clerk/nextjs";
import { clerkAppearance } from "@/lib/clerkAppearance";

interface SidebarProps {
  activeTab: string;
}

const NAV_ITEMS = [
  { id: "overview", index: "01", label: "Overview", href: "/intelligence" },
  { id: "discover", index: "02", label: "Discover", href: "/" },
  { id: "map", index: "03", label: "Intelligence Map", href: "/map" },
  { id: "saved", index: "04", label: "Saved Leads", href: "/leads" },
  { id: "settings", index: "05", label: "Settings", href: "/settings" },
];

function ContourMark() {
  return (
    <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true" className="shrink-0">
      <rect x="0.5" y="0.5" width="33" height="33" fill="none" stroke="#2b2b2b" />
      <g fill="none" stroke="#ece7db">
        <ellipse cx="17" cy="17" rx="3.2" ry="2.4" strokeOpacity="0.95" />
        <ellipse cx="17.8" cy="16.6" rx="7" ry="5.2" strokeOpacity="0.65" />
        <ellipse cx="16.4" cy="17.6" rx="11" ry="8.2" strokeOpacity="0.4" />
        <circle cx="17" cy="17" r="0.9" fill="#ece7db" stroke="none" />
      </g>
    </svg>
  );
}

function NavList({
  activeTab,
  collapsed,
  onNavigate,
}: {
  activeTab: string;
  collapsed?: boolean;
  onNavigate?: () => void;
}) {
  return (
    <nav className="flex-1 space-y-1 p-3" aria-label="Primary">
      {NAV_ITEMS.map((item) => {
        const active = activeTab === item.id;
        return (
          <Link
            key={item.id}
            href={item.href}
            prefetch={item.id === "settings" ? false : undefined}
            onClick={onNavigate}
            title={collapsed ? item.label : undefined}
            aria-current={active ? "page" : undefined}
            className={`group relative flex items-center gap-3 rounded-[2px] px-3 py-2.5 text-sm transition-colors duration-200 ${
              active
                ? "bg-panel-2 font-medium text-bone"
                : "text-fog hover:bg-panel hover:text-bone"
            }`}
          >
            {active && (
              <span className="absolute left-0 top-1/2 h-5 w-[2px] -translate-y-1/2 bg-bone" aria-hidden="true" />
            )}
            <span
              className={`font-mono text-[10px] tracking-widest ${active ? "text-bone" : "text-mist group-hover:text-fog"}`}
            >
              {item.index}
            </span>
            {!collapsed && <span className="truncate">{item.label}</span>}
            {!collapsed && active && (
              <span className="ml-auto font-mono text-[10px] text-mist" aria-hidden="true">●</span>
            )}
          </Link>
        );
      })}
    </nav>
  );
}

function Brand({ collapsed }: { collapsed?: boolean }) {
  return (
    <div className="flex items-center gap-3 border-b border-line-soft px-4 py-4">
      <ContourMark />
      {!collapsed && (
        <div className="min-w-0">
          <p className="truncate text-[15px] font-semibold tracking-tight text-bone">
            Prospect<span className="text-fog">Lens</span>
          </p>
          <p className="font-mono text-[9px] uppercase tracking-[0.24em] text-mist">
            Lead Intelligence
          </p>
        </div>
      )}
    </div>
  );
}

function AuthControl({ collapsed }: { collapsed?: boolean }) {
  return (
    <>
      <Show when="signed-in">
        <UserButton appearance={clerkAppearance} />
      </Show>
      <Show when="signed-out">
        <Link
          href="/sign-in"
          aria-label="Sign in"
          className="pl-btn-ghost !px-3 !py-1.5 text-xs"
        >
          {collapsed ? "→" : "Sign in"}
        </Link>
      </Show>
    </>
  );
}

export const Sidebar = ({ activeTab }: SidebarProps) => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    if (!mobileOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobileOpen(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [mobileOpen]);

  return (
    <>
      {/* Mobile top bar */}
      <div className="pl-glass fixed inset-x-0 top-0 z-40 flex items-center gap-3 px-4 py-3 md:hidden">
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          aria-label="Open navigation"
          className="flex h-9 w-9 items-center justify-center rounded-[2px] border border-line-strong bg-panel text-bone"
        >
          <span className="space-y-1" aria-hidden="true">
            <span className="block h-px w-4 bg-current" />
            <span className="block h-px w-4 bg-current" />
            <span className="block h-px w-4 bg-current" />
          </span>
        </button>
        <ContourMark />
        <span className="font-semibold tracking-tight text-bone">
          Prospect<span className="text-fog">Lens</span>
        </span>
        <div className="ml-auto flex items-center">
          <AuthControl />
        </div>
      </div>

      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 md:hidden">
            <motion.button
              type="button"
              aria-label="Close navigation"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="absolute inset-0 bg-black/80 backdrop-blur-sm"
              onClick={() => setMobileOpen(false)}
            />
            <motion.aside
              initial={{ x: -288 }}
              animate={{ x: 0 }}
              exit={{ x: -288 }}
              transition={{ type: "spring", stiffness: 320, damping: 32 }}
              className="absolute left-0 top-0 flex h-full w-72 flex-col border-r border-line bg-abyss shadow-2xl"
            >
              <Brand />
              <NavList activeTab={activeTab} onNavigate={() => setMobileOpen(false)} />
              <div className="space-y-3 border-t border-line-soft p-4">
                <AuthControl />
                <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-mist">
                  Field system · online
                </p>
              </div>
            </motion.aside>
          </div>
        )}
      </AnimatePresence>

      {/* Desktop collapsible sidebar */}
      <aside
        className={`${collapsed ? "w-20" : "w-64"} sticky top-0 hidden h-screen shrink-0 flex-col self-start border-r border-line bg-abyss/90 backdrop-blur-xl transition-[width] duration-300 md:flex`}
      >
        <Brand collapsed={collapsed} />
        <NavList activeTab={activeTab} collapsed={collapsed} />
        <div className="space-y-3 border-t border-line-soft p-3">
          <div className="flex items-center gap-2.5 px-1">
            <AuthControl collapsed={collapsed} />
            {!collapsed && (
              <span className="font-mono text-[10px] uppercase tracking-[0.16em] text-mist">
                Account
              </span>
            )}
          </div>
          {!collapsed && (
            <p className="flex items-center gap-2 px-1 font-mono text-[10px] uppercase tracking-[0.18em] text-mist">
              <span className="pl-pulse-dot h-1.5 w-1.5 rounded-full bg-bone" aria-hidden="true" />
              Field system online
            </p>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-expanded={!collapsed}
            className="pl-btn-ghost w-full !px-3 text-xs"
          >
            {collapsed ? "→" : "← Collapse"}
          </button>
        </div>
      </aside>
    </>
  );
};
