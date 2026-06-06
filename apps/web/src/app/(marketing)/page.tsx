import type { Metadata } from "next";

import { FAQ } from "@/components/landing/faq";
import { FeaturesGrid } from "@/components/landing/features-grid";
import { FinalCta } from "@/components/landing/final-cta";
import { Hero } from "@/components/landing/hero";
import { HowItWorks } from "@/components/landing/how-it-works";
import { ProblemSection } from "@/components/landing/problem-section";
import { StatsStrip } from "@/components/landing/stats-strip";

export const metadata: Metadata = {
  title: "Restaurant Intelligence — Forecasts your line cooks can trust",
  description:
    "Champion/challenger forecasting plus drift-aware retraining, in a single dashboard. Built for restaurant groups who can't afford to over-prep or run out.",
  robots: { index: true, follow: true },
};

export default function LandingPage() {
  return (
    <>
      <Hero />
      <StatsStrip />
      <ProblemSection />
      <FeaturesGrid />
      <HowItWorks />
      <FAQ />
      <FinalCta />
    </>
  );
}
