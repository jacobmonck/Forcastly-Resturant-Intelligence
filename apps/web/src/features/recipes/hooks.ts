"use client";

import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { PAGINATED_GC_TIME, STALE_TIME } from "@/lib/api/cache-tiers";
import { queryKeys } from "@/lib/api/query-keys";
import type {
  IngredientInput,
  RecipeCreateInput,
  RecipeUpdateInput,
  UUID,
} from "@/types/api";

import { recipesApi } from "./api";

export function useIngredients(
  businessId: UUID | null,
  params: { page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId ? queryKeys.ingredients(businessId, params) : ["ingredients", "none"],
    queryFn: () => recipesApi.listIngredients(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.static,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useRecipes(
  businessId: UUID | null,
  params: { page?: number; page_size?: number } = {},
) {
  return useQuery({
    queryKey: businessId ? queryKeys.recipes(businessId, params) : ["recipes", "none"],
    queryFn: () => recipesApi.listRecipes(businessId!, params),
    enabled: !!businessId,
    staleTime: STALE_TIME.long,
    gcTime: PAGINATED_GC_TIME,
    placeholderData: keepPreviousData,
  });
}

export function useRecipe(businessId: UUID | null, recipeId: UUID | null) {
  return useQuery({
    queryKey:
      businessId && recipeId
        ? queryKeys.recipe(businessId, recipeId)
        : ["recipes", "none"],
    queryFn: () => recipesApi.getRecipe(businessId!, recipeId!),
    enabled: !!businessId && !!recipeId,
    staleTime: STALE_TIME.long,
  });
}

export function useCreateIngredient(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: IngredientInput) => recipesApi.createIngredient(businessId, payload),
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "ingredients"] }),
  });
}

export function useCreateRecipe(businessId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: RecipeCreateInput) => recipesApi.createRecipe(businessId, payload),
    onSuccess: () =>
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "recipes"] }),
  });
}

export function useUpdateRecipe(businessId: UUID, recipeId: UUID) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: RecipeUpdateInput) =>
      recipesApi.updateRecipe(businessId, recipeId, payload),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["businesses", businessId, "recipes"] });
      qc.invalidateQueries({ queryKey: queryKeys.recipe(businessId, recipeId) });
    },
  });
}
