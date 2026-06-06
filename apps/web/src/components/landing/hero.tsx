import { DashboardPreview } from "./dashboard-preview";
import { WaitlistForm } from "./waitlist-form";

export function Hero() {
  return (
    <section
      id="waitlist"
      className="relative overflow-hidden bg-gradient-to-b from-slate-50 to-white"
    >
      <div className="mx-auto grid max-w-6xl gap-12 px-6 pt-16 pb-20 md:grid-cols-12 md:pt-24">
        <div className="md:col-span-7">
          <h1 className="text-4xl font-bold tracking-tight text-slate-900 md:text-5xl">
            Forecasts your line cooks can trust.
          </h1>
          <p className="mt-5 max-w-xl text-base text-slate-600 md:text-lg">
            Three forecasting models race on your sales data. The most
            accurate one ships — and it retrains itself when the world
            changes. Built for restaurant groups that can&apos;t afford to
            over-prep or run out.
          </p>
          <div className="mt-7">
            <WaitlistForm source="hero" />
          </div>
        </div>
        <div className="md:col-span-5">
          <DashboardPreview />
        </div>
      </div>
    </section>
  );
}
