"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  getBaseline,
  startPolling,
  stopPolling,
  useIsPolling,
} from "@/lib/api/live-polling";
import { queryKeys } from "@/lib/api/query-keys";
import type { TrainedModel, UUID } from "@/types/api";

import { trainedModelsApi } from "./api";

const trainedModelsPollKey = (businessId: UUID) => `trained-models:${businessId}`;

function newestTrainedAt(rows: TrainedModel[]): string {
  return rows.reduce<string>(
    (acc, r) => (r.trained_at > acc ? r.trained_at : acc),
    "",
  );
}

export function useIsTrainedModelsLive(businessId: UUID | null): boolean {
  return useIsPolling(businessId ? trainedModelsPollKey(businessId) : null);
}

export function useTrainedModels(businessId: UUID | null) {
  const pollKey = businessId ? trainedModelsPollKey(businessId) : null;
  const isPolling = useIsPolling(pollKey);

  return useQuery({
    queryKey: businessId ? queryKeys.trainedModels(businessId) : ["models", "none"],
    queryFn: async () => {
      const rows = await trainedModelsApi.list(businessId!);
      if (pollKey) {
        const baseline = getBaseline(pollKey);
        if (baseline && newestTrainedAt(rows) > baseline) {
          stopPolling(pollKey);
        }
      }
      return rows;
    },
    enabled: !!businessId,
    // Only poll while a retrain is in flight — the trigger mutation flags it.
    refetchInterval: isPolling ? 3_000 : false,
  });
}

export function useTriggerRetrain(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (modelKind: string = "lightgbm") =>
      trainedModelsApi.retrain(businessId, modelKind),
    onSuccess: () => {
      const current = qc.getQueryData<TrainedModel[]>(
        queryKeys.trainedModels(businessId),
      );
      const baseline = current ? newestTrainedAt(current) : "";
      startPolling(trainedModelsPollKey(businessId), { baseline });
      qc.invalidateQueries({ queryKey: queryKeys.trainedModels(businessId) });
    },
  });
}
