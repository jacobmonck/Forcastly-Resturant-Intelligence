const STEPS = [
  {
    n: "01",
    title: "Plug in your sales history",
    body: "Upload a CSV or connect your POS. We onboard one business at a time so nothing breaks.",
  },
  {
    n: "02",
    title: "Forecasts go live in days",
    body: "Models train per business. The champion engine runs nightly. You see accuracy per horizon and a live model leaderboard.",
  },
  {
    n: "03",
    title: "Prep and ordering on rails",
    body: "Suggested orders land in your team's inbox. Approve, override, or auto-send. Manual + automated triggers, side by side.",
  },
];

export function HowItWorks() {
  return (
    <section id="how-it-works" className="bg-slate-50">
      <div className="mx-auto max-w-6xl px-6 py-20">
        <div className="mb-12 text-center">
          <h2 className="text-3xl font-bold tracking-tight text-slate-900">
            How it works
          </h2>
        </div>
        <div className="grid gap-8 md:grid-cols-3">
          {STEPS.map((s) => (
            <div key={s.n} className="border-t-2 border-slate-900 pt-5">
              <div className="font-mono text-xs tracking-widest text-indigo-600">
                {s.n}
              </div>
              <h3 className="mt-2 text-lg font-semibold text-slate-900">
                {s.title}
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">
                {s.body}
              </p>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
