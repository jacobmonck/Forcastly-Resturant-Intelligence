"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import {
  getBaseline,
  startPolling,
  stopPolling,
  useIsPolling,
} from "@/lib/api/live-polling";
import { queryKeys } from "@/lib/api/query-keys";
import type { EngineChoiceInput, ForecastEngineChoice, UUID } from "@/types/api";

import { forecastEngineApi } from "./api";

const leaderboardPollKey = (businessId: UUID) => `forecast-engine:leaderboard:${businessId}`;

function newestEvaluatedAt(rows: ForecastEngineChoice[]): string {
  return rows.reduce<string>(
    (acc, r) => (r.last_evaluated_at > acc ? r.last_evaluated_at : acc),
    "",
  );
}

export function useIsLeaderboardLive(businessId: UUID | null): boolean {
  return useIsPolling(businessId ? leaderboardPollKey(businessId) : null);
}

export function useForecastEngineLeaderboard(businessId: UUID | null) {
  const pollKey = businessId ? leaderboardPollKey(businessId) : null;
  const isPolling = useIsPolling(pollKey);

  return useQuery({
    queryKey: businessId
      ? queryKeys.forecastEngineLeaderboard(businessId)
      : ["forecast-engine", "leaderboard", "none"],
    queryFn: async () => {
      const rows = await forecastEngineApi.getLeaderboard(businessId!);
      // Stop polling early once a row newer than the trigger-time baseline
      // arrives. Saves up to ~4 minutes of unnecessary 3s polling after the
      // worker finishes well under the 5-minute window.
      if (pollKey) {
        const baseline = getBaseline(pollKey);
        if (baseline && newestEvaluatedAt(rows) > baseline) {
          stopPolling(pollKey);
        }
      }
      return rows;
    },
    enabled: !!businessId,
    refetchInterval: isPolling ? 3_000 : false,
  });
}

export function useTriggerEngineEvaluation(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => forecastEngineApi.triggerEvaluation(businessId),
    onSuccess: () => {
      const current = qc.getQueryData<ForecastEngineChoice[]>(
        queryKeys.forecastEngineLeaderboard(businessId),
      );
      // Snapshot the newest evaluation timestamp before the worker writes
      // a fresher one — the leaderboard query uses this to know when to
      // stop polling early.
      const baseline = current ? newestEvaluatedAt(current) : "";
      startPolling(leaderboardPollKey(businessId), { baseline });
      qc.invalidateQueries({
        queryKey: queryKeys.forecastEngineLeaderboard(businessId),
      });
      qc.invalidateQueries({
        queryKey: ["businesses", businessId, "backtest-jobs"],
      });
    },
  });
}

export function useSetEngineChoice(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: EngineChoiceInput) =>
      forecastEngineApi.setChoice(businessId, payload),
    onSuccess: () => {
      qc.invalidateQueries({
        queryKey: queryKeys.forecastEngineLeaderboard(businessId),
      });
    },
  });
}
