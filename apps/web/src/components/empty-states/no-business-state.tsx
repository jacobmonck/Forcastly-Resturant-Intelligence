"use client";

import Link from "next/link";
import { Building2 } from "lucide-react";

import { Button } from "@/components/ui/button";

import { EmptyState } from "./empty-state";

export function NoBusinessState() {
  return (
    <EmptyState
      icon={Building2}
      title="No business selected"
      description="Pick a business from the top bar, or create one to get started."
      action={
        <Button asChild>
          <Link href="/businesses">Manage businesses</Link>
        </Button>
      }
    />
  );
}
