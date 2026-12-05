import type { Metadata } from "next";
import { MockBanner } from "@/components/Shell";
import { Example } from "@/site/Example";
import { Hero } from "@/site/Hero";
import { Process } from "@/site/Process";
import { SiteHeader } from "@/site/SiteHeader";
import { Approach, Capabilities, FinalCta, Problem, SiteFooter, Trust } from "@/site/Story";

export const metadata: Metadata = {
  title: { absolute: "Dual Lens · Two Perspectives. One Fair Evaluation." },
  description: "Hackathon evaluation with two independent AI evaluators, deterministic score verification and human review when needed.",
};

/** The public website. Everyone can read it; the application pages still need a login. */
export default function HomePage() {
  return (
    <div className="site bg-canvas">
      <MockBanner />
      <SiteHeader />
      <main>
        <Hero />
        <Problem />
        <Approach />
        <Process />
        <Example />
        <Capabilities />
        <Trust />
        <FinalCta />
      </main>
      <SiteFooter />
    </div>
  );
}
