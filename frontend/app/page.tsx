import type { Metadata } from "next";
import { Hero } from "@/site/Hero";
import { Rangefinder } from "@/site/Rangefinder";
import { Process } from "@/site/Process";
import { SiteHeader } from "@/site/SiteHeader";
import { Approach, Capabilities, FinalCta, Problem, SiteFooter, Trust } from "@/site/Story";

export const metadata: Metadata = {
  title: { absolute: "Dual Lens: two perspectives, one fair evaluation" },
  description: "Hackathon evaluation with two independent AI evaluators, one fixed rule, and a judge when they disagree.",
};

/** The public website. Everyone can read it; the application pages still need a login. */
export default function HomePage() {
  return (
    <div className="site bg-canvas">
      <SiteHeader />
      <main>
        <Hero />
        <Problem />
        <Approach />
        <Process />
        <section id="scoring" className="dl-score-section">
          <div className="dl-wrap">
            <div>
              <p className="dl-kicker">Score simulator</p>
              <h2>Try the five-mark rule.</h2>
              <p>Move the sliders to compare two valid scores. At a gap of five marks or less, the final score is their average. A larger gap goes to a judge.</p>
              <p>Missing evidence or an invalid response always requires review, regardless of the gap.</p>
            </div>
            <Rangefinder />
          </div>
        </section>
        <Capabilities />
        <Trust />
        <FinalCta />
      </main>
      <SiteFooter />
    </div>
  );
}
