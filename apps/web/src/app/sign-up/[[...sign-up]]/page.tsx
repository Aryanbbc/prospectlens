"use client";

import { Suspense } from "react";
import { SignUp } from "@clerk/nextjs";
import { clerkAppearance } from "@/lib/clerkAppearance";

export default function SignUpPage() {
  return (
    <main className="flex min-h-screen items-center justify-center px-5 py-16">
      <Suspense fallback={null}>
        <SignUp
          routing="path"
          path="/sign-up"
          signInUrl="/sign-in"
          fallbackRedirectUrl="/"
          appearance={clerkAppearance}
        />
      </Suspense>
    </main>
  );
}
