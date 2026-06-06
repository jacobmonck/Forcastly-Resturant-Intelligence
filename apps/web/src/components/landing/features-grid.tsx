import { Zap, TrendingUp, Brain, PackageCheck } from "lucide-react";

const FEATURES = [
  {
    icon: Zap,
    title: "Three engines compete for every forecast.",
    body: "Chronos-2, LightGBM, and a seasonal baseline race on rolling backtests. The most accurate one ships — per location, per time horizon. No vendor lock-in to a single algorithm.",
    kicker: "champion/challenger engine",
  },
  {
    icon: TrendingUp,
    title: "Models retrain themselves before you notice.",
    body: "Forecasts get checked against actuals daily. When accuracy drops 20% below baseline, the model retrains automatically. You see what changed in a clean audit log.",
    kicker: "drift-aware retraining",
  },
  {
    icon: Brain,
    title: "A model tuned to your menu, not the average.",
    body: "Every business gets its own LightGBM model, fine-tuned on its sales history, menu mix, and seasonality. Multi-location groups get one per concept.",
    kicker: "per-business fine-tuning",
  },
  {
    icon: PackageCheck,
    title: "Prep sheets and orders, ready to ship.",
    body: "Forecasts flow into prep and purchase-order recommendations. Approve manually, set guardrails, or let it run on autopilot. You stay in control.",
    kicker: "ordering automation",
  },
];

export function FeaturesGrid() {
  return (
    <section id="features" className="bg-white">
      <div className="mx-auto max-w-6xl px-6 py-20">
        <div className="mb-12 text-center">
          <h2 className="text-3xl font-bold tracking-tight text-slate-900">
            What&apos;s inside
          </h2>
        </div>
        <div className="grid gap-6 md:grid-cols-2">
          {FEATURES.map(({ icon: Icon, title, body, kicker }) => (
            <article
              key={kicker}
              className="rounded-2xl border border-slate-200 bg-white p-7 transition-shadow hover:shadow-md"
            >
              <div className="mb-4 inline-flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                <Icon className="h-5 w-5" />
              </div>
              <h3 className="text-lg font-semibold text-slate-900">{title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                {body}
              </p>
              <span className="mt-4 inline-block rounded-full bg-indigo-50 px-3 py-1 font-mono text-[11px] text-indigo-600">
                {kicker}
              </span>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
