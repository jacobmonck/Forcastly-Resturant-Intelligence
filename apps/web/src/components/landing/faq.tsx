"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";

const ITEMS = [
  {
    q: "How long until I get access?",
    a: "We're onboarding restaurant groups in waves. Early access typically lands within a few weeks of joining, with white-glove setup.",
  },
  {
    q: "What POS systems do you support?",
    a: "We're integration-agnostic on day one — you can upload sales history as a CSV. POS connectors roll out as customers ask for them.",
  },
  {
    q: "How do you know the forecasts are accurate?",
    a: "We track forecast error (WAPE, a standard accuracy metric) on every model, every day. Our current benchmark sits around 12% on a 7-day horizon. You'll see the same metrics in your dashboard.",
  },
  {
    q: "Can my group run multiple locations on one account?",
    a: "Yes — multi-tenancy is built in. Each location gets its own forecasting models, but you manage them as one group.",
  },
  {
    q: "What happens if a model goes wrong?",
    a: "Three safety nets: a challenger model takes over if it's more accurate, your model retrains itself when accuracy drifts, and you can override any forecast manually.",
  },
];

export function FAQ() {
  // Per the spec: items expand independently — a Set, not a single index.
  const [open, setOpen] = useState<Set<number>>(new Set());
  const toggle = (i: number) => {
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(i)) next.delete(i);
      else next.add(i);
      return next;
    });
  };

  return (
    <section id="faq" className="bg-white">
      <div className="mx-auto max-w-3xl px-6 py-20">
        <h2 className="mb-10 text-center text-3xl font-bold tracking-tight text-slate-900">
          Frequently asked
        </h2>
        <div className="space-y-3">
          {ITEMS.map((item, i) => {
            const isOpen = open.has(i);
            return (
              <div
                key={item.q}
                className="overflow-hidden rounded-xl border border-slate-200 bg-white"
              >
                <button
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={`faq-panel-${i}`}
                  onClick={() => toggle(i)}
                  className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left text-sm font-medium text-slate-900 transition hover:bg-slate-50"
                >
                  <span>{item.q}</span>
                  <ChevronDown
                    className={`h-4 w-4 shrink-0 text-slate-400 transition-transform ${isOpen ? "rotate-180" : ""}`}
                    aria-hidden
                  />
                </button>
                {isOpen && (
                  <div
                    id={`faq-panel-${i}`}
                    role="region"
                    className="border-t border-slate-100 px-5 py-4 text-sm leading-relaxed text-slate-600"
                  >
                    {item.a}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
