"use client";

import Link from "next/link";
import { ChefHat } from "lucide-react";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth/use-auth";

export function MarketingNav() {
  const { session, loading } = useAuth();
  // During initial load, render the logged-out shell. Once the session
  // resolves, swap in 'Go to app'. Rendering the authed CTA
  // speculatively would cause a visible flash for logged-out visitors,
  // who are the audience here.
  const showAppLink = !loading && session;

  return (
    <header className="sticky top-0 z-30 w-full border-b border-slate-200/80 bg-white/80 backdrop-blur">
      <nav className="mx-auto flex h-14 max-w-6xl items-center justify-between px-6">
        <Link href="/" className="flex items-center gap-2">
          <span className="grid h-7 w-7 place-items-center rounded-md bg-gradient-to-br from-indigo-500 to-cyan-500 text-white shadow-sm">
            <ChefHat className="h-4 w-4" />
          </span>
          <span className="text-sm font-semibold tracking-tight">
            Restaurant&nbsp;Intelligence
          </span>
        </Link>

        <div className="hidden items-center gap-7 text-sm text-slate-600 md:flex">
          <a href="#features" className="hover:text-slate-900">Features</a>
          <a href="#how-it-works" className="hover:text-slate-900">How it works</a>
          <a href="#faq" className="hover:text-slate-900">FAQ</a>
        </div>

        <div className="flex items-center gap-3">
          {showAppLink ? (
            <Button asChild size="sm">
              <Link href="/dashboard">Go to app</Link>
            </Button>
          ) : (
            <>
              <Link
                href="/sign-in"
                className="text-sm text-slate-700 hover:text-slate-900"
              >
                Sign in
              </Link>
              <Button asChild size="sm">
                <Link href="#waitlist">Join waitlist</Link>
              </Button>
            </>
          )}
        </div>
      </nav>
    </header>
  );
}
