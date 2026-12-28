import { GeistMono } from "geist/font/mono";
import { GeistSans } from "geist/font/sans";
import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { Shell } from "@/components/Shell";
import { AuthProvider } from "@/lib/auth";
import { HealthProvider } from "@/lib/health";
import "./globals.css";
import "@/presentation/stage.css";
import "@/presentation/demo.css";

export const metadata: Metadata = {
  title: { default: "Dual Lens", template: "%s | Dual Lens" },
  description: "Two perspectives. One fair evaluation.",
};

export const viewport: Viewport = { themeColor: "#ffffff" };

/** Pages are built for each view, because the Content Security Policy needs a new number every time (proxy.ts). */
export const dynamic = "force-dynamic";

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" data-scroll-behavior="smooth" className={`${GeistSans.variable} ${GeistMono.variable}`}>
      <body className="min-h-screen font-sans">
        <HealthProvider>
          <AuthProvider>
            <Shell>{children}</Shell>
          </AuthProvider>
        </HealthProvider>
      </body>
    </html>
  );
}
