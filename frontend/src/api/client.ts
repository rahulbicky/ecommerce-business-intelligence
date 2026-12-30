import type {
  AIQueryResponse,
  CategoryRevenueItem,
  ChatTurn,
  CohortRetentionItem,
  DeliverySLAResponse,
  ExecutiveKPIResponse,
  ForecastMetricItem,
  ForecastSeriesResponse,
  HealthResponse,
  MLSegmentSummaryItem,
  ModelPerformanceResponse,
  MonthlyTrendItem,
  PCAResponse,
  RecommendationsResponse,
  RFMSegmentItem,
  SellerPerformanceItem,
  StateRevenueItem,
} from '../types/api';

const RAW_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || 'http://127.0.0.1:8000/api/v1';
const API_BASE_URL = RAW_BASE_URL.endsWith('/api/v1') ? RAW_BASE_URL : `${RAW_BASE_URL}/api/v1`;

async function requestJson<T>(
  path: string,
  options: { method?: 'GET' | 'POST'; body?: unknown; signal?: AbortSignal; timeoutMs?: number } = {}
): Promise<T> {
  const controller = new AbortController();
  const timeoutMs = options.timeoutMs ?? 30_000;
  const timer = setTimeout(() => controller.abort(new Error('timeout')), timeoutMs);
  const onExternalAbort = () => controller.abort(options.signal?.reason);
  options.signal?.addEventListener('abort', onExternalAbort, { once: true });

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      method: options.method ?? 'GET',
      headers: options.body ? { 'Content-Type': 'application/json' } : undefined,
      body: options.body ? JSON.stringify(options.body) : undefined,
      signal: controller.signal,
    });
  } catch (err) {
    if (controller.signal.aborted && !options.signal?.aborted) {
      throw new Error(`Request timed out after ${Math.round(timeoutMs / 1000)}s. Please try again.`);
    }
    throw err;
  } finally {
    clearTimeout(timer);
    options.signal?.removeEventListener('abort', onExternalAbort);
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errJson = (await res.json()) as { detail?: string };
      if (errJson.detail) detail = errJson.detail;
    } catch {
      // Ignore JSON parse failure
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

function buildQuery(params: Record<string, string | number | undefined | null>): string {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') {
      sp.set(k, String(v));
    }
  });
  const qs = sp.toString();
  return qs ? `?${qs}` : '';
}

export const apiClient = {
  getHealth: (signal?: AbortSignal) => requestJson<HealthResponse>('/health', { signal }),

  getExecutiveKpis: (
    params: { start_date?: string; end_date?: string; state?: string },
    signal?: AbortSignal
  ) => requestJson<ExecutiveKPIResponse>(`/executive/kpis${buildQuery(params)}`, { signal }),

  getMonthlyTrends: (
    params: { start_date?: string; end_date?: string; state?: string },
    signal?: AbortSignal
  ) => requestJson<MonthlyTrendItem[]>(`/executive/trends${buildQuery(params)}`, { signal }),

  getTopCategories: (
    params: { limit?: number; start_date?: string; end_date?: string; state?: string },
    signal?: AbortSignal
  ) => requestJson<CategoryRevenueItem[]>(`/executive/top-categories${buildQuery(params)}`, { signal }),

  getStateRevenue: (
    params: { limit?: number; start_date?: string; end_date?: string },
    signal?: AbortSignal
  ) => requestJson<StateRevenueItem[]>(`/executive/states${buildQuery(params)}`, { signal }),

  getRfmSegments: (signal?: AbortSignal) =>
    requestJson<RFMSegmentItem[]>('/customers/rfm', { signal }),

  getMlSegments: (signal?: AbortSignal) =>
    requestJson<MLSegmentSummaryItem[]>('/customers/ml-segments', { signal }),

  getPcaPoints: (
    params: { limit?: number; offset?: number; cluster_id?: number },
    signal?: AbortSignal
  ) => requestJson<PCAResponse>(`/customers/pca${buildQuery(params)}`, { signal }),

  getCohortRetention: (limit = 300, signal?: AbortSignal) =>
    requestJson<CohortRetentionItem[]>(`/customers/cohort-retention?limit=${limit}`, { signal }),

  getForecastSeries: (horizon: '30d' | '90d', granularity: 'daily' | 'weekly' = 'daily', signal?: AbortSignal) =>
    requestJson<ForecastSeriesResponse>(`/forecasting/series?horizon=${horizon}&granularity=${granularity}`, { signal }),

  getForecastMetrics: (signal?: AbortSignal) =>
    requestJson<ForecastMetricItem[]>('/forecasting/metrics', { signal }),

  getRecommendations: (
    params: { level: 'category' | 'product'; source_item?: string; limit?: number },
    signal?: AbortSignal
  ) => requestJson<RecommendationsResponse>(`/recommendations${buildQuery(params)}`, { signal }),

  getSellerPerformance: (params: { limit?: number; state?: string }, signal?: AbortSignal) =>
    requestJson<SellerPerformanceItem[]>(`/sellers/performance${buildQuery(params)}`, { signal }),

  getDeliverySla: (params: { limit?: number; state?: string }, signal?: AbortSignal) =>
    requestJson<DeliverySLAResponse>(`/delivery/sla${buildQuery(params)}`, { signal }),

  getModelPerformance: (signal?: AbortSignal) =>
    requestJson<ModelPerformanceResponse>('/models/performance', { signal }),

  askAiAssistant: (payload: { question: string; history: ChatTurn[] }, signal?: AbortSignal) =>
    requestJson<AIQueryResponse>('/ai/query', {
      method: 'POST',
      body: payload,
      signal,
      timeoutMs: 45_000,
    }),
};
