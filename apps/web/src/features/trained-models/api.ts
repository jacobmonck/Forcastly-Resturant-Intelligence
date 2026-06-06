import { apiFetch } from "@/lib/api/client";
import type { ModelTrainingTrigger, TrainedModel, UUID } from "@/types/api";

export const trainedModelsApi = {
  list: (businessId: UUID) =>
    apiFetch<TrainedModel[]>(`/businesses/${businessId}/models`),
  retrain: (businessId: UUID, modelKind: string = "lightgbm") =>
    apiFetch<ModelTrainingTrigger>(
      `/businesses/${businessId}/models/retrain`,
      { method: "POST", body: { model_kind: modelKind } },
    ),
};
