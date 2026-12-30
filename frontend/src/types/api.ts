export interface WarehouseTableStatus {
  table_name: string;
  row_count: number;
  checksum_revenue: number | null;
  duration_ms: number;
  status: string;
  refreshed_at: string;
}

export interface HealthResponse {
  status: string;
  database_connected: boolean;
  cache: Record<string, number>;
  warehouse_tables: WarehouseTableStatus[];
}

export interface ExecutiveKPIResponse {
  total_orders: number;
  unique_customers: number;
  total_revenue: number;
  aov: number;
  repeat_customers: number;
  repeat_purchase_rate: number;
  on_time_delivery_pct: number;
  avg_delivery_days: number;
  filters_applied: {
    start_date: string | null;
    end_date: string | null;
    state: string | null;
  };
}

export interface MonthlyTrendItem {
  year_month_str: string;
  revenue: number;
  orders: number;
}

export interface CategoryRevenueItem {
  product_category: string;
  revenue: number;
  orders: number;
  items_sold: number;
}

export interface StateRevenueItem {
  customer_state: string;
  revenue: number;
  orders: number;
  unique_customers: number;
}

export interface RFMSegmentItem {
  rfm_segment: string;
  customers: number;
  avg_recency_days: number;
  avg_frequency: number;
  avg_spend: number;
  total_revenue: number;
}

export interface MLSegmentSummaryItem {
  cluster_id: number;
  segment_label: string;
  customer_count: number;
  customer_share_pct: number;
  avg_recency_days: number;
  avg_frequency: number;
  avg_monetary: number;
  total_revenue: number;
  recommendation: string;
}

export interface PCAPointItem {
  cluster_id: number;
  segment_label: string;
  pca_1: number;
  pca_2: number;
  recency_days: number;
  frequency: number;
  monetary: number;
}

export interface PCAResponse {
  total_returned: number;
  limit: number;
  offset: number;
  points: PCAPointItem[];
}

export interface CohortRetentionItem {
  cohort_month: string;
  cohort_size: number;
  months_since_first: number;
  active_customers: number;
  retention_pct: number;
}

export interface ForecastPointItem {
  forecast_date: string;
  model_name: string;
  predicted_revenue: number;
  lower_ci: number | null;
  upper_ci: number | null;
}

export interface CategoryForecastItem {
  product_category: string;
  forecast_30d_revenue: number;
}

export interface ForecastSeriesResponse {
  horizon: '30d' | '90d';
  granularity: 'daily' | 'weekly';
  historical_notice: string;
  series: ForecastPointItem[];
  category_forecasts: CategoryForecastItem[];
}

export interface ForecastMetricItem {
  model_name: string;
  granularity: string;
  mae: number;
  rmse: number;
  mape: number | null;
  wape: number;
  smape: number;
  is_best: number;
  train_start: string;
  train_end: string;
  test_start: string;
  test_end: string;
}

export interface RecommendationItem {
  rank_order: number;
  recommended_item: string;
  score_type: string;
  support: number | null;
  confidence: number | null;
  lift: number | null;
}

export interface AssociationRuleItem {
  level: string;
  antecedents: string;
  consequents: string;
  support: number;
  confidence: number;
  lift: number;
}

export interface RecommendationsResponse {
  level: 'category' | 'product';
  source_item: string | null;
  available_sources: string[];
  recommendations: RecommendationItem[];
  top_rules: AssociationRuleItem[];
  methodology_note: string;
}

export interface SellerPerformanceItem {
  seller_id: string;
  seller_state: string;
  orders: number;
  items_sold: number;
  revenue: number;
  freight: number;
}

export interface PaymentMethodItem {
  payment_type: string;
  orders: number;
  total_value: number;
  avg_installments: number;
}

export interface DeliveryStateSLAItem {
  customer_state: string;
  delivered_orders: number;
  avg_delivery_days: number;
  late_delivery_pct: number;
}

export interface DeliverySLAResponse {
  payment_methods: PaymentMethodItem[];
  delivery_by_state: DeliveryStateSLAItem[];
}

export interface ChatTurn {
  role: 'user' | 'assistant';
  content: string;
}

export interface AIQueryResponse {
  question: string;
  intent: string;
  llm_mode: string;
  answer: string;
  sql_query: string | null;
  sql_result: Array<Record<string, unknown>>;
  chart_spec: Record<string, unknown> | null;
  verified: boolean;
  verification_notes: string[];
  workflow_steps: string[];
  limitations: string[];
  latency_ms?: number;
  llm_calls?: number;
}

export interface ModelPerformanceResponse {
  dataset_summary: Record<string, unknown>;
  segmentation_metrics: Record<string, unknown>;
  forecasting_metrics: Record<string, unknown>;
  market_basket_metrics: Record<string, unknown>;
}
