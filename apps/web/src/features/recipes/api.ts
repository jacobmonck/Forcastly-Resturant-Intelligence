import { apiFetch } from "@/lib/api/client";
import type {
  Ingredient,
  IngredientInput,
  Paginated,
  Recipe,
  RecipeCreateInput,
  RecipeUpdateInput,
  UUID,
} from "@/types/api";

export const recipesApi = {
  listIngredients: (
    businessId: UUID,
    params: { page?: number; page_size?: number } = {},
  ) =>
    apiFetch<Paginated<Ingredient>>(`/businesses/${businessId}/ingredients`, {
      query: params,
    }),
  createIngredient: (businessId: UUID, payload: IngredientInput) =>
    apiFetch<Ingredient>(`/businesses/${businessId}/ingredients`, {
      method: "POST",
      body: payload,
    }),
  updateIngredient: (
    businessId: UUID,
    ingredientId: UUID,
    payload: Partial<IngredientInput>,
  ) =>
    apiFetch<Ingredient>(`/businesses/${businessId}/ingredients/${ingredientId}`, {
      method: "PATCH",
      body: payload,
    }),

  listRecipes: (businessId: UUID, params: { page?: number; page_size?: number } = {}) =>
    apiFetch<Paginated<Recipe>>(`/businesses/${businessId}/recipes`, { query: params }),
  createRecipe: (businessId: UUID, payload: RecipeCreateInput) =>
    apiFetch<Recipe>(`/businesses/${businessId}/recipes`, {
      method: "POST",
      body: payload,
    }),
  updateRecipe: (businessId: UUID, recipeId: UUID, payload: RecipeUpdateInput) =>
    apiFetch<Recipe>(`/businesses/${businessId}/recipes/${recipeId}`, {
      method: "PATCH",
      body: payload,
    }),
  getRecipe: (businessId: UUID, recipeId: UUID) =>
    apiFetch<Recipe>(`/businesses/${businessId}/recipes/${recipeId}`),
  getItemRecipe: (businessId: UUID, itemId: UUID) =>
    apiFetch<Recipe>(`/businesses/${businessId}/items/${itemId}/recipe`),
};
