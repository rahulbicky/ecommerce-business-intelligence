import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiClient } from '../api/client';
import {
  ChartCard,
  ErrorBanner,
  LoadingSkeleton,
  NoticeBanner,
} from '../components/ui/DashboardPrimitives';
import { formatBRL, formatCompactBRL } from '../utils/format';

export function RevenueForecastingPage() {
  const [horizon, setHorizon] = useState<'30d' | '90d'>('30d');
  const [granularity, setGranularity] = useState<'daily' | 'weekly'>('daily');

  const seriesQuery = useQuery({
    queryKey: ['forecast-series', horizon, granularity],
    queryFn: ({ signal }) => apiClient.getForecastSeries(horizon, granularity, signal),
  });

  const metricsQuery = useQuery({
    queryKey: ['forecast-metrics'],
    queryFn: ({ signal }) => apiClient.getForecastMetrics(signal),
  });

  return (
    <div className="space-y-6">
      <NoticeBanner tone="warning">
        <strong>Historical Dataset Demonstration:</strong>{' '}
        {seriesQuery.data?.historical_notice ??
          'Olist data ends in 2018-10 with a wind-down cliff after 2018-08-24 (forecasting cutoff: 2018-08-22). Forecasts demonstrate historical post-cutoff continuation, not current market predictions.'}
      </NoticeBanner>

      <ChartCard
        title={`Next ${horizon.toUpperCase()} ${granularity === 'weekly' ? 'Weekly' : 'Daily'} Revenue Forecast (Post-2018-08-22 Cutoff)`}
        subtitle="Selected via 3-fold rolling-origin validation with 95% uncertainty bounds"
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex rounded-lg border border-slate-300 p-0.5 dark:border-slate-700">
              {(['daily', 'weekly'] as const).map((g) => (
                <button
                  key={g}
                  type="button"
                  onClick={() => setGranularity(g)}
                  className={`rounded-md px-3 py-1 text-xs font-medium capitalize ${
                    granularity === g
                      ? 'bg-[#FF7900] text-white'
                      : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                  }`}
                >
                  {g}
                </button>
              ))}
            </div>
            <div className="inline-flex rounded-lg border border-slate-300 p-0.5 dark:border-slate-700">
              {(['30d', '90d'] as const).map((h) => (
                <button
                  key={h}
                  type="button"
                  onClick={() => setHorizon(h)}
                  className={`rounded-md px-3 py-1 text-xs font-medium ${
                    horizon === h
                      ? 'bg-[#FF7900] text-white'
                      : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                  }`}
                >
                  {h.toUpperCase()}
                </button>
              ))}
            </div>
          </div>
        }
      >
        {seriesQuery.isLoading ? (
          <LoadingSkeleton rows={3} />
        ) : seriesQuery.isError ? (
          <ErrorBanner message={seriesQuery.error.message} onRetry={() => seriesQuery.refetch()} />
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={seriesQuery.data?.series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                <XAxis dataKey="forecast_date" tick={{ fontSize: 11, fill: '#94A3B8' }} />
                <YAxis tickFormatter={formatCompactBRL} tick={{ fontSize: 11, fill: '#94A3B8' }} />
                <Tooltip
                  formatter={(val: number) => formatBRL(val)}
                  contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                />
                <Line type="monotone" dataKey="predicted_revenue" stroke="#FF7900" strokeWidth={2.5} dot={false} />
                <Line type="monotone" dataKey="upper_ci" stroke="#38BDF8" strokeDasharray="4 4" dot={false} />
                <Line type="monotone" dataKey="lower_ci" stroke="#94A3B8" strokeDasharray="4 4" dot={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ChartCard title="Top 5 Categories — 30-Day Forecasted Revenue">
          {seriesQuery.isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={seriesQuery.data?.category_forecasts ?? []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                  <XAxis dataKey="product_category" tick={{ fontSize: 10, fill: '#94A3B8' }} />
                  <YAxis tickFormatter={formatCompactBRL} tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <Tooltip
                    formatter={(val: number) => formatBRL(val)}
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                  />
                  <Bar dataKey="forecast_30d_revenue" fill="#38BDF8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard title="Chronological Out-of-Sample Model Comparison">
          {metricsQuery.isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : metricsQuery.isError ? (
            <ErrorBanner message={metricsQuery.error.message} onRetry={() => metricsQuery.refetch()} />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">Model</th>
                    <th className="py-2 pr-3">Granularity</th>
                    <th className="py-2 pr-3">MAE</th>
                    <th className="py-2 pr-3">RMSE</th>
                    <th className="py-2 pr-3">WAPE</th>
                    <th className="py-2">sMAPE</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {(metricsQuery.data ?? []).map((m) => (
                    <tr key={`${m.model_name}-${m.granularity}`}>
                      <td className="py-2 pr-3 font-medium">
                        {m.model_name}{' '}
                        {m.is_best === 1 && (
                          <span className="ml-1 rounded bg-[#FF7900]/20 px-1.5 py-0.5 text-[10px] text-[#FF7900]">
                            BEST
                          </span>
                        )}
                      </td>
                      <td className="py-2 pr-3 capitalize">{m.granularity}</td>
                      <td className="py-2 pr-3">{formatBRL(m.mae)}</td>
                      <td className="py-2 pr-3">{formatBRL(m.rmse)}</td>
                      <td className="py-2 pr-3">{m.wape.toFixed(2)}%</td>
                      <td className="py-2">{m.smape.toFixed(2)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </ChartCard>
      </div>
    </div>
  );
}
