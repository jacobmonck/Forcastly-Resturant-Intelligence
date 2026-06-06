export function DashboardPreview() {
  return (
    <div
      aria-hidden
      className="rounded-2xl border border-slate-200 bg-white p-3 shadow-xl shadow-slate-900/5"
    >
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
          Golden Spoon · 7-day
        </span>
        <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
          LightGBM (champion)
        </span>
        <span className="ml-auto rounded-md bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
          WAPE 11.8%
        </span>
      </div>
      <svg viewBox="0 0 700 140" preserveAspectRatio="none" className="block h-32 w-full">
        <defs>
          <linearGradient id="hero-area" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#6366f1" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#6366f1" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path
          d="M0,110 L40,100 L80,105 L120,82 L160,90 L200,62 L240,72 L280,46 L320,56 L360,32 L400,40 L440,22 L480,30 L520,14 L560,20 L600,8 L640,12 L680,6 L700,4 L700,140 L0,140 Z"
          fill="url(#hero-area)"
        />
        <path
          d="M0,110 L40,100 L80,105 L120,82 L160,90 L200,62 L240,72 L280,46 L320,56 L360,32 L400,40 L440,22 L480,30 L520,14 L560,20 L600,8 L640,12 L680,6 L700,4"
          stroke="#6366f1"
          strokeWidth="2"
          fill="none"
        />
        <circle cx="520" cy="14" r="5" fill="#06b6d4" />
      </svg>
    </div>
  );
}
