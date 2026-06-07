"use client";

import { useQuery } from "@tanstack/react-query";

import { fetchModelHealth, type ModelHealth, type ModelHealthStatus } from "./api";

export type { ModelHealth, ModelHealthStatus };

export function useModelHealth(businessId: string | null | undefined) {
  return useQuery({
    queryKey: ["model-health", businessId],
    queryFn: () => fetchModelHealth(businessId!),
    enabled: Boolean(businessId),
    refetchInterval: 60_000,
  });
}
