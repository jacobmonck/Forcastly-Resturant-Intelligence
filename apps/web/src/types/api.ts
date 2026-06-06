/**
 * Domain types that mirror the FastAPI Pydantic schemas the dashboard
 * consumes. Hand-written so:
 *
 *  - the editor has IntelliSense before `pnpm generate:api` runs, and
 *  - components have stable types even if the generator output changes
 *    field ordering.
 *
 * When the generated `paths` type is in place, the API client is the
 * authoritative URL surface; these types describe the response shapes
 * the UI binds against. Keep them in sync with the FastAPI module schemas.
 */

export type UUID = string;
export type ISODate = string; // e.g. "2026-06-01"
export type ISODateTime = string;

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

// ── Auth / users ─────────────────────────────────────────────────────────────

export interface User {
  id: UUID;
  email: string;
  full_name: string | null;
  is_active: boolean;
  is_superuser: boolean;
  created_at: ISODateTime;
}

export interface Membership {
  id: UUID;
  business_id: UUID;
  role: string;
  is_active: boolean;
}

export interface Me {
  user: User;
  memberships: Membership[];
}

// ── Businesses ───────────────────────────────────────────────────────────────

export interface Business {
  id: UUID;
  name: string;
  slug: string;
  email: string | null;
  phone: string | null;
  timezone: string;
  vertical: string | null;
  is_active: boolean;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface BusinessCreateInput {
  name: string;
  slug: string;
  email?: string | null;
  phone?: string | null;
  timezone?: string;
  vertical?: string | null;
}

export interface BusinessUpdateInput {
  name?: string;
  email?: string | null;
  phone?: string | null;
  timezone?: string;
  vertical?: string | null;
  is_active?: boolean;
}

// ── Locations ────────────────────────────────────────────────────────────────

export interface Location {
  id: UUID;
  business_id: UUID;
  name: string;
  external_ref: string | null;
  city: string | null;
  state: string | null;
  country: string;
  timezone: string;
  latitude: number | null;
  longitude: number | null;
  is_active: boolean;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface LocationCreateInput {
  name: string;
  external_ref?: string | null;
  address_line1?: string | null;
  address_line2?: string | null;
  city?: string | null;
  state?: string | null;
  postal_code?: string | null;
  country?: string;
  timezone?: string;
  latitude?: number | null;
  longitude?: number | null;
}

export type LocationUpdateInput = Partial<LocationCreateInput> & { is_active?: boolean };

// ── Items ────────────────────────────────────────────────────────────────────

export interface Item {
  id: UUID;
  business_id: UUID;
  name: string;
  sku: string | null;
  external_ref: string | null;
  category: string | null;
  unit: string;
  price: number | null;
  is_active: boolean;
  is_forecastable: boolean;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface ItemCreateInput {
  name: string;
  sku?: string | null;
  external_ref?: string | null;
  category?: string | null;
  unit?: string;
  price?: number | null;
  is_forecastable?: boolean;
  location_ids?: UUID[] | null;
}

export type ItemUpdateInput = Partial<Omit<ItemCreateInput, "location_ids">> & {
  is_active?: boolean;
};

// ── Forecasting ──────────────────────────────────────────────────────────────

export type JobStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface ForecastJob {
  id: UUID;
  business_id: UUID;
  status: JobStatus | string;
  horizon_days: number;
  engine: string | null;
  model_id: string;
  forecast_start_date: ISODate | null;
  forecast_end_date: ISODate | null;
  error_message: string | null;
  queued_at: ISODateTime;
  started_at: ISODateTime | null;
  completed_at: ISODateTime | null;
}

export interface ForecastResult {
  id: UUID;
  forecast_job_id: UUID;
  business_id: UUID;
  location_id: UUID;
  item_id: UUID;
  date: ISODate;
  predicted_units_low: number;
  predicted_units_expected: number;
  predicted_units_high: number;
  model_id: string;
  created_at: ISODateTime;
}

export interface ForecastJobCreateInput {
  horizon_days: number;
  location_ids?: UUID[] | null;
  item_ids?: UUID[] | null;
  forecast_start_date?: ISODate | null;
}

export interface BacktestJob {
  id: UUID;
  business_id: UUID;
  status: JobStatus | string;
  holdout_days: number;
  engine: string | null;
  model_id: string;
  is_evaluation: boolean;
  error_message: string | null;
  queued_at: ISODateTime;
  started_at: ISODateTime | null;
  completed_at: ISODateTime | null;
}

export interface BacktestResult {
  id: UUID;
  backtest_job_id: UUID;
  business_id: UUID;
  location_id: UUID;
  item_id: UUID;
  date: ISODate;
  actual_units: number;
  predicted_units_low: number;
  predicted_units_expected: number;
  predicted_units_high: number;
}

export interface BacktestMetric {
  id: UUID;
  backtest_job_id: UUID;
  scope: string;
  location_id: UUID | null;
  item_id: UUID | null;
  mae: number | null;
  rmse: number | null;
  mean_error: number | null;
  wape: number | null;
  bias_direction: string | null;
  n_observations: number;
}

export interface BacktestJobCreateInput {
  holdout_days: number;
  location_ids?: UUID[] | null;
  item_ids?: UUID[] | null;
}

// ── Forecast engine selection (champion/challenger) ─────────────────────────

export type EngineCandidateMetrics = {
  wape: number;
  mae: number | null;
  rmse: number | null;
  mean_error: number | null;
  n_observations: number;
  backtest_job_id?: string;
};

export interface ForecastEngineChoice {
  id: UUID;
  business_id: UUID;
  horizon_bucket: "short" | "medium" | "long" | string;
  chosen_engine: string;
  source: "rolling_backtest" | "cold_start_vertical" | "cold_start_global" | "manual" | string;
  last_evaluated_at: ISODateTime;
  metrics_json: Record<string, EngineCandidateMetrics> | null;
}

export interface EngineEvaluationTrigger {
  business_id: UUID;
  status: string;
  message: string;
}

export interface EngineChoiceInput {
  horizon_bucket: "short" | "medium" | "long";
  chosen_engine: string;
}

// ── Per-business trained models (object-storage-backed) ─────────────────────

export interface TrainedModel {
  id: UUID;
  business_id: UUID;
  model_kind: string;  // "lightgbm" today; "chronos_lora" reserved
  version: string;
  storage_uri: string;
  training_start_date: ISODate | null;
  training_end_date: ISODate | null;
  trained_at: ISODateTime;
  baseline_wape: number | null;
  metrics_json: Record<string, unknown> | null;
  is_active: boolean;
}

export interface ModelTrainingTrigger {
  business_id: UUID;
  model_kind: string;
  status: string;
  message: string;
}

// ── Team / members ───────────────────────────────────────────────────────────

export type MemberRole = "owner" | "admin" | "member";

export interface Member {
  membership_id: UUID;
  user_id: UUID;
  business_id: UUID;
  email: string;
  full_name: string | null;
  role: MemberRole;
  is_active: boolean;
  created_at: ISODateTime;
}

export interface AddMemberInput {
  email: string;
  role: MemberRole;
}

export interface UpdateMemberInput {
  role?: MemberRole;
  is_active?: boolean;
}

export interface BusinessInvite {
  id: UUID;
  business_id: UUID;
  role: MemberRole;
  created_by_user_id: UUID;
  expires_at: ISODateTime;
  max_uses: number;
  uses_count: number;
  is_revoked: boolean;
  created_at: ISODateTime;
}

// Returned only by POST /invites — the plaintext `code` lives in this shape
// for one HTTP round trip then disappears (only its hash is persisted).
export interface CreatedInvite extends BusinessInvite {
  code: string;
}

export interface CreateInviteInput {
  role: MemberRole;
  expires_in_days?: number;
  max_uses?: number;
}

export interface InvitePreview {
  business_id: UUID;
  business_name: string;
  role: MemberRole;
  expires_at: ISODateTime;
}

// ── Sales / covariates ───────────────────────────────────────────────────────

export interface SalesObservation {
  id: UUID;
  business_id: UUID;
  location_id: UUID;
  item_id: UUID;
  date: ISODate;
  units_sold: number;
  revenue: number | null;
  source: string;
  created_at: ISODateTime;
  updated_at: ISODateTime;
}

export interface SalesObservationInput {
  location_id?: UUID;
  location_external_ref?: string;
  item_id?: UUID;
  item_external_ref?: string;
  date: ISODate;
  units_sold: number;
  revenue?: number | null;
  source?: string;
}

export interface CovariateObservation {
  id: UUID;
  business_id: UUID;
  location_id: UUID;
  date: ISODate;
  kind: string;
  float_value: number | null;
  int_value: number | null;
  bool_value: boolean | null;
  source: string | null;
  created_at: ISODateTime;
}

export interface CovariateInput {
  location_id: UUID;
  date: ISODate;
  kind: string;
  float_value?: number | null;
  int_value?: number | null;
  bool_value?: boolean | null;
  source?: string | null;
}

// ── Weather ──────────────────────────────────────────────────────────────────

export interface WeatherLocationStatus {
  location_id: UUID;
  location_name: string;
  has_coordinates: boolean;
  latest_weather_date: ISODate | null;
  earliest_weather_date: ISODate | null;
  observation_count: number;
  missing_kinds: string[];
}

export interface WeatherStatus {
  provider: string;
  locations: WeatherLocationStatus[];
}

// ── Inventory / recipes ─────────────────────────────────────────────────────

export interface InventorySnapshot {
  id: UUID;
  business_id: UUID;
  location_id: UUID;
  ingredient_id: UUID;
  snapshot_date: ISODate;
  quantity_on_hand: number;
  unit: string;
  notes: string | null;
  created_at: ISODateTime;
}

export interface InventorySnapshotInput {
  location_id: UUID;
  ingredient_id: UUID;
  snapshot_date: ISODate;
  quantity_on_hand: number;
  unit: string;
  notes?: string | null;
}

export interface Ingredient {
  id: UUID;
  business_id: UUID;
  name: string;
  unit: string;
  external_ref: string | null;
  created_at: ISODateTime;
}

export interface IngredientInput {
  name: string;
  unit: string;
  external_ref?: string | null;
}

export interface RecipeComponent {
  id: UUID;
  ingredient_id: UUID;
  quantity: number;
  unit: string;
}

export interface RecipeComponentInput {
  ingredient_id: UUID;
  quantity: number;
  unit: string;
}

export interface Recipe {
  id: UUID;
  business_id: UUID;
  item_id: UUID;
  name: string;
  yield_units: number;
  components: RecipeComponent[];
  created_at: ISODateTime;
}

export interface RecipeCreateInput {
  item_id: UUID;
  name: string;
  yield_units: number;
  components: RecipeComponentInput[];
}

export interface RecipeUpdateInput {
  name?: string;
  yield_units?: number;
  components?: RecipeComponentInput[];
}

// ── Suppliers / ordering ────────────────────────────────────────────────────

export interface Supplier {
  id: UUID;
  business_id: UUID;
  name: string;
  email: string | null;
  phone: string | null;
  contact_name: string | null;
  is_active: boolean;
  order_lead_days: number;
  created_at: ISODateTime;
}

export interface SupplierInput {
  name: string;
  email?: string | null;
  phone?: string | null;
  contact_name?: string | null;
  order_lead_days?: number;
}

export type SupplierUpdateInput = Partial<SupplierInput> & { is_active?: boolean };

export interface SupplierItem {
  id: UUID;
  supplier_id: UUID;
  ingredient_id: UUID;
  business_id: UUID;
  supplier_sku: string | null;
  case_size: number;
  case_unit: string;
  price_per_case: number | null;
  min_order_cases: number;
  is_preferred: boolean;
  is_active: boolean;
  created_at: ISODateTime;
}

export interface SupplierItemInput {
  ingredient_id: UUID;
  supplier_sku?: string | null;
  case_size: number;
  case_unit: string;
  price_per_case?: number | null;
  min_order_cases?: number;
  is_preferred?: boolean;
}

export type SupplierItemUpdateInput = Partial<Omit<SupplierItemInput, "ingredient_id">> & {
  is_active?: boolean;
};

export interface SupplierOrderLine {
  id: UUID;
  ingredient_id: UUID;
  supplier_item_id: UUID;
  cases_to_order: number;
  case_size: number;
  case_unit: string;
  total_units: number;
  price_per_case: number | null;
  line_total: number | null;
  reason: string | null;
}

export interface SupplierOrder {
  id: UUID;
  business_id: UUID;
  recommendation_id: UUID;
  supplier_id: UUID;
  location_id: UUID;
  status: string;
  total_amount: number | null;
  approved_at: ISODateTime | null;
  email_sent_at: ISODateTime | null;
  lines: SupplierOrderLine[];
  created_at: ISODateTime;
}

export interface OrderRecommendation {
  id: UUID;
  business_id: UUID;
  forecast_job_id: UUID;
  location_id: UUID;
  status: string;
  recommendation_date: ISODate;
  delivery_date: ISODate | null;
  supplier_orders: SupplierOrder[];
  created_at: ISODateTime;
}

export interface OrderRecommendationCreateInput {
  forecast_job_id: UUID;
  location_id: UUID;
  delivery_date?: ISODate | null;
}

// ── POS / email integrations ────────────────────────────────────────────────

export interface POSConnection {
  id: UUID;
  business_id: UUID;
  provider: string;
  environment: string;
  is_active: boolean;
  last_sync_at: ISODateTime | null;
  created_at: ISODateTime;
}

export interface POSSyncRun {
  id: UUID;
  connection_id: UUID;
  business_id: UUID;
  sync_type: string;
  status: string;
  records_fetched: number;
  records_created: number;
  records_updated: number;
  error_message: string | null;
  started_at: ISODateTime;
  completed_at: ISODateTime | null;
}

export interface EmailStatus {
  provider: string;
  is_configured: boolean;
  from_address: string;
}

export interface EmailMessage {
  id: UUID;
  business_id: UUID;
  supplier_order_id: UUID | null;
  provider: string;
  provider_message_id: string | null;
  to_address: string;
  from_address: string;
  subject: string;
  status: string;
  error_message: string | null;
  sent_at: ISODateTime | null;
  created_at: ISODateTime;
}

// ── Notifications ───────────────────────────────────────────────────────────

export interface Notification {
  id: UUID;
  business_id: UUID;
  kind: string;
  title: string;
  body: string | null;
  reference_type: string | null;
  reference_id: string | null;
  is_read: boolean;
  created_at: ISODateTime;
  read_at: ISODateTime | null;
}

// ── Dashboard summary ───────────────────────────────────────────────────────

export interface ForecastJobSummary {
  id: UUID;
  status: string;
  horizon_days: number;
  forecast_start_date: ISODate | null;
  forecast_end_date: ISODate | null;
  completed_at: ISODateTime | null;
  queued_at: ISODateTime;
}

export interface JobStatusCounts {
  queued: number;
  running: number;
  completed: number;
  failed: number;
}

export interface DemandForecastPoint {
  date: ISODate;
  expected_units: number;
  low_units: number;
  high_units: number;
}

export interface TopRiskItem {
  item_id: UUID;
  location_id: UUID;
  item_name: string | null;
  expected_units: number;
  high_units: number;
  low_units: number;
  uncertainty: number;
}

export interface IntegrationHealth {
  pos_connected: boolean;
  pos_last_sync_at: ISODateTime | null;
  pos_recent_failures: number;
  weather_provider: string;
  weather_locations_with_coverage: number;
  weather_locations_missing_coordinates: number;
  email_provider: string;
  email_configured: boolean;
  email_recent_failures: number;
}

export interface NotificationSummary {
  id: UUID;
  kind: string;
  title: string;
  body: string | null;
  is_read: boolean;
  reference_type: string | null;
  reference_id: string | null;
  created_at: ISODateTime;
}

export interface PendingSupplierOrderSummary {
  id: UUID;
  supplier_id: UUID;
  location_id: UUID;
  status: string;
  total_amount: number | null;
  created_at: ISODateTime;
}

export interface DashboardSummary {
  business_id: UUID;
  generated_at: ISODateTime;
  latest_forecast: ForecastJobSummary | null;
  forecast_job_counts: JobStatusCounts;
  upcoming_demand: DemandForecastPoint[];
  top_high_demand_items: TopRiskItem[];
  stockout_risk_count: number;
  waste_risk_count: number;
  pending_supplier_orders: PendingSupplierOrderSummary[];
  pending_supplier_order_count: number;
  unread_notification_count: number;
  recent_notifications: NotificationSummary[];
  integrations: IntegrationHealth;
}
