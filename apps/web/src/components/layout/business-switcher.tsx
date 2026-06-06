"use client";

import { useEffect } from "react";
import { Building2, ChevronsUpDown, Plus } from "lucide-react";
import { useRouter } from "next/navigation";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Button } from "@/components/ui/button";
import { useBusinessesList } from "@/features/businesses/hooks";
import { useActiveBusinessStore } from "@/lib/active-business";

export function BusinessSwitcher() {
  const router = useRouter();
  const activeBusinessId = useActiveBusinessStore((s) => s.activeBusinessId);
  const setActiveBusinessId = useActiveBusinessStore((s) => s.setActiveBusinessId);
  const { data, isLoading, isError } = useBusinessesList({ page_size: 100 });

  // Auto-select the first business if none has been picked yet, OR if the
  // persisted active id no longer matches any returned business (e.g. that
  // business was deleted in another session and child resources cascaded).
  useEffect(() => {
    if (!data?.items.length) return;
    const stillExists = data.items.some((b) => b.id === activeBusinessId);
    if (!activeBusinessId || !stillExists) {
      setActiveBusinessId(data.items[0].id);
    }
  }, [activeBusinessId, data, setActiveBusinessId]);

  const activeBusiness = data?.items.find((b) => b.id === activeBusinessId);

  if (isLoading) {
    return (
      <Button variant="outline" size="sm" className="w-56 justify-start" disabled>
        <Building2 className="h-4 w-4" />
        Loading businesses…
      </Button>
    );
  }

  if (isError || !data) {
    return (
      <Button variant="outline" size="sm" className="w-56 justify-start" disabled>
        <Building2 className="h-4 w-4" />
        Couldn&apos;t load businesses
      </Button>
    );
  }

  if (data.items.length === 0) {
    return (
      <Button
        variant="outline"
        size="sm"
        className="w-56 justify-start"
        onClick={() => router.push("/businesses")}
      >
        <Plus className="h-4 w-4" />
        Create a business
      </Button>
    );
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="outline" size="sm" className="w-56 justify-between">
          <span className="flex items-center gap-2 truncate">
            <Building2 className="h-4 w-4 shrink-0" />
            <span className="truncate">{activeBusiness?.name ?? "Select business"}</span>
          </span>
          <ChevronsUpDown className="h-4 w-4 opacity-50" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-56">
        <DropdownMenuLabel>Switch business</DropdownMenuLabel>
        <DropdownMenuSeparator />
        {data.items.map((b) => (
          <DropdownMenuItem
            key={b.id}
            onSelect={() => setActiveBusinessId(b.id)}
            className="cursor-pointer"
          >
            <div className="flex flex-col">
              <span className="text-sm">{b.name}</span>
              <span className="text-xs text-muted-foreground">{b.slug}</span>
            </div>
          </DropdownMenuItem>
        ))}
        <DropdownMenuSeparator />
        <DropdownMenuItem
          onSelect={() => router.push("/businesses")}
          className="cursor-pointer"
        >
          <Plus className="mr-2 h-4 w-4" />
          New business
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
