"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Bell, LogOut, User } from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { useActiveBusinessId } from "@/lib/active-business";
import { useAuth } from "@/lib/auth/use-auth";
import { useUnreadNotificationCount } from "@/features/notifications/hooks";

import { BusinessSwitcher } from "./business-switcher";

export function TopBar() {
  const router = useRouter();
  const { session, signOut } = useAuth();
  const activeBusinessId = useActiveBusinessId();
  const { data: unread } = useUnreadNotificationCount(activeBusinessId);

  const onSignOut = async () => {
    await signOut();
    router.replace("/sign-in");
  };

  return (
    <header className="flex h-14 items-center justify-between border-b bg-card px-4 md:px-6">
      <div className="flex items-center gap-3">
        <BusinessSwitcher />
      </div>
      <div className="flex items-center gap-3">
        <Link href="/notifications" className="relative" aria-label="Notifications">
          <Button variant="ghost" size="icon">
            <Bell className="h-5 w-5" />
          </Button>
          {unread && unread.unread > 0 ? (
            <Badge
              variant="destructive"
              className="absolute -right-1 -top-1 h-5 min-w-5 px-1 py-0 text-[10px]"
            >
              {unread.unread > 99 ? "99+" : unread.unread}
            </Badge>
          ) : null}
        </Link>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="ghost" size="icon" aria-label="Account">
              <User className="h-5 w-5" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuLabel className="font-normal">
              <div className="flex flex-col">
                <span className="text-sm font-medium">
                  {session?.displayName ?? session?.email ?? "Account"}
                </span>
                {session?.email && (
                  <span className="text-xs text-muted-foreground">{session.email}</span>
                )}
              </div>
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={() => router.push("/settings")}>
              Settings
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={onSignOut}>
              <LogOut className="mr-2 h-4 w-4" />
              Sign out
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
