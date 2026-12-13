import type { Metadata } from "next";
import { Geist, Geist_Mono, Instrument_Serif } from "next/font/google";
import { ClerkProvider } from "@clerk/nextjs";
import { TopoBackground } from "@/components/TopoBackground";
import { MotionPreferenceApplier } from "@/components/MotionPreferenceApplier";
import { MotionProvider } from "@/components/MotionProvider";
import { ClerkAuthBridge } from "@/components/ClerkAuthBridge";
import { clerkAppearance } from "@/lib/clerkAppearance";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
  display: "swap",
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
  display: "swap",
});

const instrumentSerif = Instrument_Serif({
  variable: "--font-instrument-serif",
  subsets: ["latin"],
  weight: ["400"],
  style: ["italic", "normal"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "ProspectLens — Lead Intelligence",
  description:
    "Discover local businesses, audit their websites, and score opportunity with explainable intelligence.",
};

function ClerkConfigError() {
  return (
    <main className="flex min-h-screen items-center justify-center px-5">
      <div className="pl-corners pl-surface max-w-md px-8 py-10 text-center">
        <p className="pl-eyebrow">Configuration error</p>
        <h1 className="pl-display mt-4 text-3xl uppercase text-bone">
          Authentication is <span className="pl-serif-accent normal-case text-bone-dim">not configured.</span>
        </h1>
        <p className="mt-4 text-sm leading-relaxed text-fog">
          ProspectLens fail-closes without Clerk credentials: no protected
          functionality is available. Set{" "}
          <code className="font-mono text-bone">NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY</code>{" "}
          in <code className="font-mono text-bone">apps/web/.env.local</code> (see{" "}
          <code className="font-mono text-bone">apps/web/.env.example</code> and{" "}
          <code className="font-mono text-bone">docs/SETUP.md</code>), then restart
          the dev server or rebuild.
        </p>
      </div>
    </main>
  );
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  const publishableKey = process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY;

  return (
    <html
      lang="en"
      className={`dark ${geistSans.variable} ${geistMono.variable} ${instrumentSerif.variable}`}
    >
      <body className="bg-void text-bone antialiased">
        <MotionPreferenceApplier />
        <TopoBackground />
        {publishableKey ? (
          <ClerkProvider publishableKey={publishableKey} appearance={clerkAppearance}>
            <ClerkAuthBridge />
            <MotionProvider>
              <div className="relative z-10">{children}</div>
            </MotionProvider>
          </ClerkProvider>
        ) : (
          <div className="relative z-10">
            <ClerkConfigError />
          </div>
        )}
      </body>
    </html>
  );
}
