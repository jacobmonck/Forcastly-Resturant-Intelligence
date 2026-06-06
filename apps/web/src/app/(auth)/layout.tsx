import { ChefHat } from "lucide-react";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="relative grid min-h-screen place-items-center overflow-hidden bg-gradient-to-br from-emerald-50 via-amber-50 to-rose-50 px-4">
      {/* Decorative blurred blobs — purely visual, no interaction. */}
      <div
        aria-hidden
        className="pointer-events-none absolute -top-32 -left-32 h-72 w-72 rounded-full bg-emerald-300/40 blur-3xl"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute -bottom-32 -right-32 h-72 w-72 rounded-full bg-amber-300/40 blur-3xl"
      />

      <div className="relative w-full max-w-sm space-y-6">
        <div className="flex items-center justify-center gap-2">
          <span className="grid h-9 w-9 place-items-center rounded-lg bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-lg shadow-emerald-500/30">
            <ChefHat className="h-5 w-5" />
          </span>
          <span className="text-base font-semibold tracking-tight">
            Restaurant&nbsp;Intelligence
          </span>
        </div>
        {children}
      </div>
    </div>
  );
}
