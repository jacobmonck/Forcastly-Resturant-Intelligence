import Link from "next/link";

export function MarketingFooter() {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-4 px-6 py-8 text-sm text-slate-500 sm:flex-row sm:items-center">
        <div>© 2026 Restaurant Intelligence</div>
        <div className="flex items-center gap-6">
          {/*
            Pointing to '#' until the legal pages are written — same
            pattern as a coming-soon storefront. Replace with real
            routes when those pages land.
          */}
          <Link href="#" className="hover:text-slate-700">Privacy</Link>
          <Link href="#" className="hover:text-slate-700">Terms</Link>
          <Link href="#" className="hover:text-slate-700">Contact</Link>
        </div>
      </div>
    </footer>
  );
}
