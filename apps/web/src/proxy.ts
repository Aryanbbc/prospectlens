import { clerkMiddleware, createRouteMatcher } from "@clerk/nextjs/server";
import { NextResponse } from "next/server";

/**
 * Next.js 16 proxy (formerly middleware). Protects app routes server-side;
 * `/` (landing + hero), `/sign-in`, and `/sign-up` stay public. Backend
 * JWT verification remains the authority — this is UX routing, not security.
 *
 * Fail-closed without configuration: when no publishable key is set we do
 * NOT install clerkMiddleware (it would throw); requests pass through to
 * the layout's configuration-error screen, and every protected backend
 * call still fails closed (401/503) server-side.
 */

const isProtectedRoute = createRouteMatcher([
  "/leads(.*)",
  "/intelligence(.*)",
  "/map(.*)",
  "/settings(.*)",
]);

const clerkProxy = clerkMiddleware(async (auth, req) => {
  if (isProtectedRoute(req)) {
    await auth.protect();
  }
});

// clerkMiddleware authenticates server-side and therefore requires BOTH
// keys: the publishable key (client) and CLERK_SECRET_KEY (server-only,
// never NEXT_PUBLIC_*). Without either, route protection is skipped here
// and the backend remains the fail-closed authority (401/503 on data).
export const proxy =
  process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY && process.env.CLERK_SECRET_KEY
    ? clerkProxy
    : () => NextResponse.next();

export const config = {
  matcher: [
    // Skip Next.js internals and static files; run on all page routes.
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico)$).*)",
  ],
};
