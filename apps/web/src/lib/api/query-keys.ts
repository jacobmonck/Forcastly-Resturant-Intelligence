/**
 * Query key factory. Every TanStack Query key in the app comes from here so
 * we can scope cache invalidation precisely.
 *
 * Pattern: top-level domain key first (e.g. `["businesses"]`), then
 * `business_id`, then resource sub-paths. This lets a business switch
 * invalidate `queryClient.invalidateQueries({ queryKey: ["businesses", businessId] })`
 * and refetch every page in one call.
 */

import type { UUID } from "@/types/api";

export const queryKeys = {
  me: () => ["me"] as const,
  businesses: () => ["businesses"] as const,
  business: (businessId: UUID) => ["businesses", businessId] as const,

  dashboardSummary: (businessId: UUID) =>
    ["businesses", businessId, "dashboard", "summary"] as const,

  locations: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "locations", params ?? {}] as const,

  items: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "items", params ?? {}] as const,

  forecastJobs: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "forecast-jobs", params ?? {}] as const,
  forecastJob: (businessId: UUID, jobId: UUID) =>
    ["businesses", businessId, "forecast-jobs", jobId] as const,
  forecastResults: (businessId: UUID, jobId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "forecast-jobs", jobId, "results", params ?? {}] as const,

  forecastEngineLeaderboard: (businessId: UUID) =>
    ["businesses", businessId, "forecast-engine", "leaderboard"] as const,

  trainedModels: (businessId: UUID) =>
    ["businesses", businessId, "models"] as const,

  backtestJobs: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "backtest-jobs", params ?? {}] as const,
  backtestJob: (businessId: UUID, jobId: UUID) =>
    ["businesses", businessId, "backtest-jobs", jobId] as const,
  backtestResults: (businessId: UUID, jobId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "backtest-jobs", jobId, "results", params ?? {}] as const,
  backtestMetrics: (businessId: UUID, jobId: UUID) =>
    ["businesses", businessId, "backtest-jobs", jobId, "metrics"] as const,

  salesObservations: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "sales-observations", params ?? {}] as const,
  covariates: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "covariates", params ?? {}] as const,

  weatherStatus: (businessId: UUID) =>
    ["businesses", businessId, "weather", "status"] as const,

  inventory: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "inventory", params ?? {}] as const,

  ingredients: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "ingredients", params ?? {}] as const,
  recipes: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "recipes", params ?? {}] as const,
  recipe: (businessId: UUID, recipeId: UUID) =>
    ["businesses", businessId, "recipes", recipeId] as const,
  itemRecipe: (businessId: UUID, itemId: UUID) =>
    ["businesses", businessId, "items", itemId, "recipe"] as const,

  suppliers: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "suppliers", params ?? {}] as const,
  supplier: (businessId: UUID, supplierId: UUID) =>
    ["businesses", businessId, "suppliers", supplierId] as const,
  supplierItems: (businessId: UUID, supplierId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "suppliers", supplierId, "items", params ?? {}] as const,

  orderRecommendations: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "order-recommendations", params ?? {}] as const,
  orderRecommendation: (businessId: UUID, id: UUID) =>
    ["businesses", businessId, "order-recommendations", id] as const,
  supplierOrders: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "supplier-orders", params ?? {}] as const,
  supplierOrder: (businessId: UUID, id: UUID) =>
    ["businesses", businessId, "supplier-orders", id] as const,

  posConnections: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "pos", "connections", params ?? {}] as const,
  posSyncRuns: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "pos", "sync-runs", params ?? {}] as const,

  emailStatus: (businessId: UUID) => ["businesses", businessId, "email", "status"] as const,
  emailMessages: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "email", "messages", params ?? {}] as const,

  notifications: (businessId: UUID, params?: Record<string, unknown>) =>
    ["businesses", businessId, "notifications", params ?? {}] as const,
  notificationUnreadCount: (businessId: UUID) =>
    ["businesses", businessId, "notifications", "unread-count"] as const,

  members: (businessId: UUID) =>
    ["businesses", businessId, "members"] as const,
  invites: (businessId: UUID) =>
    ["businesses", businessId, "invites"] as const,
};
