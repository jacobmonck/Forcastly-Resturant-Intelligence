import { apiFetch } from "@/lib/api/client";
import type {
  EngineChoiceInput,
  EngineEvaluationTrigger,
  ForecastEngineChoice,
  UUID,
} from "@/types/api";

export const forecastEngineApi = {
  getLeaderboard: (businessId: UUID) =>
    apiFetch<ForecastEngineChoice[]>(
      `/businesses/${businessId}/forecast-engine/leaderboard`,
    ),
  triggerEvaluation: (businessId: UUID) =>
    apiFetch<EngineEvaluationTrigger>(
      `/businesses/${businessId}/forecast-engine/evaluate`,
      { method: "POST" },
    ),
  setChoice: (businessId: UUID, payload: EngineChoiceInput) =>
    apiFetch<ForecastEngineChoice>(
      `/businesses/${businessId}/forecast-engine/choice`,
      { method: "POST", body: payload },
    ),
};
