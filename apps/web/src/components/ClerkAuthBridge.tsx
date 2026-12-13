"use client";

import { useEffect } from "react";
import { useAuth } from "@clerk/nextjs";
import { setTokenGetter } from "@/services/api";

/**
 * Bridges Clerk's React auth state into the framework-agnostic API client:
 * registers a token getter that always resolves a fresh session token via
 * Clerk's `getToken()` (which refreshes the short-lived ~60s JWT as needed).
 * Renders nothing. Must live inside <ClerkProvider>. On unmount it clears
 * the getter so no stale token can ever be sent.
 */
export function ClerkAuthBridge() {
  const { getToken, isLoaded, isSignedIn } = useAuth();

  useEffect(() => {
    if (!isLoaded || !isSignedIn) {
      setTokenGetter(null);
      return;
    }
    setTokenGetter(async () => {
      try {
        return await getToken();
      } catch {
        return null;
      }
    });
    return () => setTokenGetter(null);
  }, [getToken, isLoaded, isSignedIn]);

  return null;
}
