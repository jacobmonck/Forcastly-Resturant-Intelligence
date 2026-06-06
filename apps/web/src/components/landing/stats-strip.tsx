const STATS = [
  {
    value: "3 engines compete",
    detail: "per business · per time horizon",
    kicker: "champion/challenger",
  },
  {
    value: "~12% forecast error",
    detail: "7-day horizon · Golden Spoon benchmark",
    kicker: "WAPE",
  },
  {
    value: "Auto-retrain at 20% drop",
    detail: "daily accuracy check, retrains on drift",
    kicker: "drift-aware",
  },
];

export function StatsStrip() {
  return (
    <section className="border-y border-slate-200 bg-white">
      <div className="mx-auto grid max-w-6xl gap-8 px-6 py-12 md:grid-cols-3">
        {STATS.map((s) => (
          <div key={s.kicker} className="border-l-2 border-indigo-500 pl-5">
            <div className="text-xl font-semibold tracking-tight text-slate-900">
              {s.value}
            </div>
            <div className="mt-1 text-sm leading-relaxed text-slate-500">
              {s.detail}
            </div>
            <div className="mt-2 font-mono text-xs uppercase tracking-wider text-indigo-600">
              {s.kicker}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
