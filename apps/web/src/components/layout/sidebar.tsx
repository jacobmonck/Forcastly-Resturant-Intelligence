"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Bell,
  Boxes,
  Building2,
  ChefHat,
  Cog,
  LayoutDashboard,
  LineChart,
  MapPin,
  Package,
  Plug,
  Sun,
  Truck,
  Users,
  Utensils,
} from "lucide-react";

import { cn } from "@/lib/utils";

/**
 * Sidebar nav. Each item carries an `accent` color used to tint the icon
 * and the active-row background so the dashboard reads at a glance
 * rather than as a wall of grey.
 */
const NAV: {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  accent: string; // text-* color class for the icon when not active
}[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard, accent: "text-emerald-600" },
  { label: "Businesses", href: "/businesses", icon: Building2, accent: "text-sky-600" },
  { label: "Locations", href: "/locations", icon: MapPin, accent: "text-rose-500" },
  { label: "Items", href: "/items", icon: Utensils, accent: "text-orange-500" },
  { label: "Forecasts", href: "/forecasts", icon: LineChart, accent: "text-violet-600" },
  { label: "Backtests", href: "/backtests", icon: BarChart3, accent: "text-indigo-500" },
  { label: "Weather", href: "/weather", icon: Sun, accent: "text-amber-500" },
  { label: "Inventory", href: "/inventory", icon: Boxes, accent: "text-teal-600" },
  { label: "Recipes", href: "/recipes", icon: ChefHat, accent: "text-pink-500" },
  { label: "Suppliers", href: "/suppliers", icon: Truck, accent: "text-blue-600" },
  { label: "Ordering", href: "/ordering", icon: Package, accent: "text-orange-600" },
  { label: "Integrations", href: "/integrations", icon: Plug, accent: "text-cyan-600" },
  { label: "Notifications", href: "/notifications", icon: Bell, accent: "text-yellow-600" },
  { label: "Team", href: "/team", icon: Users, accent: "text-emerald-500" },
  { label: "Settings", href: "/settings", icon: Cog, accent: "text-slate-500" },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="hidden w-60 shrink-0 border-r bg-card md:flex md:flex-col">
      <div className="flex h-14 items-center gap-2 border-b px-4">
        <Link href="/dashboard" className="flex items-center gap-2">
          <span className="grid h-7 w-7 place-items-center rounded-md bg-gradient-to-br from-emerald-500 to-teal-600 text-white shadow-sm">
            <ChefHat className="h-4 w-4" />
          </span>
          <span className="text-sm font-semibold tracking-tight">
            Restaurant&nbsp;Intelligence
          </span>
        </Link>
      </div>
      <nav className="flex-1 overflow-y-auto p-2">
        <ul className="space-y-0.5">
          {NAV.map(({ label, href, icon: Icon, accent }) => {
            const active = pathname === href || pathname?.startsWith(`${href}/`);
            return (
              <li key={href}>
                <Link
                  href={href}
                  // `prefetch` is on by default in production, but in
                  // `next dev` it only fires on viewport entry. Forcing
                  // it true gives consistent dev-mode behavior so the
                  // first click into any sidebar entry doesn't wait on
                  // the route's JS chunk.
                  prefetch
                  className={cn(
                    "group flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors",
                    active
                      ? "bg-primary/10 font-medium text-primary"
                      : "text-foreground/70 hover:bg-muted hover:text-foreground",
                  )}
                >
                  <Icon
                    className={cn(
                      "h-4 w-4 transition-colors",
                      active ? "text-primary" : `${accent} group-hover:opacity-100`,
                    )}
                  />
                  <span>{label}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <div className="border-t px-3 py-3 text-[10px] uppercase tracking-wider text-muted-foreground">
        v0.1.0
      </div>
    </aside>
  );
}
