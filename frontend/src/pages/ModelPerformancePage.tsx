import { useQuery } from '@tanstack/react-query';
import { apiClient } from '../api/client';
import {
  ChartCard,
  ErrorBanner,
  LoadingSkeleton,
  NoticeBanner,
} from '../components/ui/DashboardPrimitives';

export function ModelPerformancePage() {
  const perfQuery = useQuery({
    queryKey: ['model-performance'],
    queryFn: ({ signal }) => apiClient.getModelPerformance(signal),
  });

  if (perfQuery.isLoading) return <LoadingSkeleton rows={4} />;
  if (perfQuery.isError) {
    return <ErrorBanner message={perfQuery.error.message} onRetry={() => perfQuery.refetch()} />;
  }

  const data = perfQuery.data;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <NoticeBanner>
        <strong>Platform & Dataset Summary:</strong> Brazilian E-Commerce Public Dataset by Olist
        (CC BY-NC-SA 4.0) — <code>2016-09-04</code> to <code>2018-10-17</code>, 98,207 valid orders,
        94,990 unique customers, <strong>R$ 15,739,137.01</strong> total valid revenue.
      </NoticeBanner>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <ChartCard
          title="Customer Segmentation (K-Means)"
          subtitle="Strengths: Clear K=3 separation | Limitation: 96.96% single-purchase skew"
        >
          <pre className="max-h-72 overflow-auto rounded-lg bg-slate-950 p-3 text-[11px] text-slate-200">
            {JSON.stringify(data.segmentation_metrics, null, 2)}
          </pre>
        </ChartCard>

        <ChartCard
          title="Revenue Forecasting"
          subtitle="Strengths: Honest chronological holdout | Limitation: High daily variance & 2018 cutoff"
        >
          <pre className="max-h-72 overflow-auto rounded-lg bg-slate-950 p-3 text-[11px] text-slate-200">
            {JSON.stringify(data.forecasting_metrics, null, 2)}
          </pre>
        </ChartCard>

        <ChartCard
          title="Market Basket (FP-Growth)"
          subtitle="Strengths: Popularity fallback | Limitation: 0.80% multi-category orders (0% Hit Rate@5)"
        >
          <pre className="max-h-72 overflow-auto rounded-lg bg-slate-950 p-3 text-[11px] text-slate-200">
            {JSON.stringify(data.market_basket_metrics, null, 2)}
          </pre>
        </ChartCard>
      </div>
    </div>
  );
}
