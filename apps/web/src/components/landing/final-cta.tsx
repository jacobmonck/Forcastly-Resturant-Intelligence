import { WaitlistForm } from "./waitlist-form";

export function FinalCta() {
  return (
    <section className="bg-white">
      <div className="mx-auto max-w-6xl px-6 pb-24">
        <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-slate-900 to-slate-800 px-8 py-16 text-center text-white shadow-xl">
          <h2 className="text-3xl font-bold tracking-tight md:text-4xl">
            Get on the list.
          </h2>
          <p className="mx-auto mt-4 max-w-xl text-base text-slate-300">
            We&apos;re onboarding restaurant groups in waves. Early access ships
            with white-glove setup.
          </p>
          <div className="mt-8 flex justify-center">
            <WaitlistForm source="final_cta" tone="dark" />
          </div>
        </div>
      </div>
    </section>
  );
}
