import type { Metadata } from "next";
import Script from "next/script";
import * as React from "react";
import { AppProviders } from "@/components/features/layout/AppProviders";
import { AppShell } from "@/components/features/layout/AppShell";
import "./globals.css";

export const metadata: Metadata = {
  title: "PlaceMate | Technical Interview & Coding Assessment Simulator",
  description:
    "Adaptive mock technical interviews with live sandboxed coding evaluation and structured hire scorecards.",
};

// Static pre-hydration script to prevent light/dark theme flash while
// respecting saved preference or system prefers-color-scheme.
// Note: This inline script will require a CSP nonce or SHA-256 hash when
// strict Content-Security-Policy headers are added in F7.
const THEME_INIT_SCRIPT = `(function(){try{var k="placemate_theme";var t=localStorage.getItem(k);var d=t==="dark"||((t==="system"||!t)&&window.matchMedia("(prefers-color-scheme: dark)").matches);var r=document.documentElement;if(d){r.classList.add("dark");r.style.colorScheme="dark";}else{r.classList.remove("dark");r.style.colorScheme="light";}}catch(e){}})();`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>): React.ReactElement {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen bg-canvas font-sans text-ink antialiased">
        <Script id="placemate-theme-init" strategy="beforeInteractive">
          {THEME_INIT_SCRIPT}
        </Script>
        <AppProviders>
          <AppShell>{children}</AppShell>
        </AppProviders>
      </body>
    </html>
  );
}
