import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiClient } from '../api/client';
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  LoadingSkeleton,
} from '../components/ui/DashboardPrimitives';
import { formatBRL, formatInt } from '../utils/format';

const CLUSTER_COLORS = ['#FF7900', '#38BDF8', '#22C55E', '#A855F7'];

export function CustomerIntelligencePage() {
  const [pcaOffset, setPcaOffset] = useState(0);
  const [clusterFilter, setClusterFilter] = useState<number | undefined>(undefined);
  const pcaLimit = 300;

  const mlSegQuery = useQuery({
    queryKey: ['cust-ml-segments'],
    queryFn: ({ signal }) => apiClient.getMlSegments(signal),
  });

  const rfmQuery = useQuery({
    queryKey: ['cust-rfm'],
    queryFn: ({ signal }) => apiClient.getRfmSegments(signal),
  });

  const pcaQuery = useQuery({
    queryKey: ['cust-pca', pcaOffset, clusterFilter],
    queryFn: ({ signal }) =>
      apiClient.getPcaPoints({ limit: pcaLimit, offset: pcaOffset, cluster_id: clusterFilter }, signal),
  });

  const cohortQuery = useQuery({
    queryKey: ['cust-cohort'],
    queryFn: ({ signal }) => apiClient.getCohortRetention(300, signal),
  });

  const cohortPivot = useMemo(() => {
    const rows = cohortQuery.data ?? [];
    const monthsSet = new Set<number>();
    const map = new Map<string, { size: number; cells: Map<number, number> }>();
    rows.forEach((r) => {
      monthsSet.add(r.months_since_first);
      if (!map.has(r.cohort_month)) {
        map.set(r.cohort_month, { size: r.cohort_size, cells: new Map() });
      }
      map.get(r.cohort_month)!.cells.set(r.months_since_first, r.retention_pct);
    });
    const cols = Array.from(monthsSet).sort((a, b) => a - b).slice(0, 12);
    const cohorts = Array.from(map.entries()).sort((a, b) => a[0].localeCompare(b[0]));
    return { cols, cohorts };
  }, [cohortQuery.data]);

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ChartCard
          title="ML K-Means Segments (K=3)"
          subtitle="Silhouette Score: 0.4021 | Davies-Bouldin: 0.8745"
        >
          {mlSegQuery.isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : mlSegQuery.isError ? (
            <ErrorBanner message={mlSegQuery.error.message} onRetry={() => mlSegQuery.refetch()} />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={mlSegQuery.data}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                  <XAxis dataKey="segment_label" tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <YAxis tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <Tooltip
                    formatter={(val: number) => formatInt(val)}
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                  />
                  <Bar dataKey="customer_count" fill="#FF7900" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard title="Traditional SQL RFM Segments" subtitle="Rule-based quintile scoring">
          {rfmQuery.isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : rfmQuery.isError ? (
            <ErrorBanner message={rfmQuery.error.message} onRetry={() => rfmQuery.refetch()} />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={rfmQuery.data}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                  <XAxis dataKey="rfm_segment" tick={{ fontSize: 10, fill: '#94A3B8' }} />
                  <YAxis tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <Tooltip
                    formatter={(val: number) => formatInt(val)}
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                  />
                  <Bar dataKey="customers" fill="#38BDF8" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>
      </div>

      {/* ML Cluster Profiles Table */}
      <ChartCard title="ML Cluster Profiles & Business Recommendations">
        {mlSegQuery.data ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Segment</th>
                  <th className="py-2 pr-3">Customers</th>
                  <th className="py-2 pr-3">Share</th>
                  <th className="py-2 pr-3">Avg Recency</th>
                  <th className="py-2 pr-3">Avg Spend</th>
                  <th className="py-2 pr-3">Total Revenue</th>
                  <th className="py-2">Recommendation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {mlSegQuery.data.map((row) => (
                  <tr key={row.cluster_id}>
                    <td className="py-2.5 pr-3 font-semibold text-[#FF7900]">{row.segment_label}</td>
                    <td className="py-2.5 pr-3">{formatInt(row.customer_count)}</td>
                    <td className="py-2.5 pr-3">{row.customer_share_pct.toFixed(2)}%</td>
                    <td className="py-2.5 pr-3">{row.avg_recency_days.toFixed(1)}d</td>
                    <td className="py-2.5 pr-3">{formatBRL(row.avg_monetary)}</td>
                    <td className="py-2.5 pr-3">{formatBRL(row.total_revenue)}</td>
                    <td className="py-2.5 text-slate-600 dark:text-slate-300">{row.recommendation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <LoadingSkeleton rows={2} />
        )}
      </ChartCard>

      {/* PCA Scatter */}
      <ChartCard
        title="2D PCA Cluster Visualization (Paginated)"
        subtitle="Non-PII customer coordinates projected onto top 2 principal components"
        actions={
          <div className="flex items-center gap-2">
            <select
              value={clusterFilter ?? ''}
              onChange={(e) => {
                setPcaOffset(0);
                setClusterFilter(e.target.value === '' ? undefined : Number(e.target.value));
              }}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="">All Clusters</option>
              <option value="0">Cluster 0</option>
              <option value="1">Cluster 1</option>
              <option value="2">Cluster 2</option>
            </select>
            <button
              type="button"
              disabled={pcaOffset === 0}
              onClick={() => setPcaOffset((o) => Math.max(0, o - pcaLimit))}
              className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs disabled:opacity-40 dark:border-slate-700"
            >
              Prev
            </button>
            <button
              type="button"
              disabled={(pcaQuery.data?.total_returned ?? 0) < pcaLimit}
              onClick={() => setPcaOffset((o) => o + pcaLimit)}
              className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs disabled:opacity-40 dark:border-slate-700"
            >
              Next
            </button>
          </div>
        }
      >
        {pcaQuery.isLoading ? (
          <LoadingSkeleton rows={3} />
        ) : pcaQuery.isError ? (
          <ErrorBanner message={pcaQuery.error.message} onRetry={() => pcaQuery.refetch()} />
        ) : !pcaQuery.data?.points.length ? (
          <EmptyState message="No PCA points available for this page." />
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                <XAxis type="number" dataKey="pca_1" name="PCA 1" tick={{ fontSize: 11, fill: '#94A3B8' }} />
                <YAxis type="number" dataKey="pca_2" name="PCA 2" tick={{ fontSize: 11, fill: '#94A3B8' }} />
                <Tooltip
                  cursor={{ strokeDasharray: '3 3' }}
                  contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                />
                <Scatter data={pcaQuery.data.points} fill="#FF7900">
                  {pcaQuery.data.points.map((pt, idx) => (
                    <Cell key={idx} fill={CLUSTER_COLORS[pt.cluster_id % CLUSTER_COLORS.length]} />
                  ))}
                </Scatter>
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      {/* Cohort Retention Heatmap */}
      <ChartCard title="Monthly Cohort Retention Heatmap (%)" subtitle="Precomputed wh_cohort_retention">
        {cohortQuery.isLoading ? (
          <LoadingSkeleton rows={3} />
        ) : cohortQuery.isError ? (
          <ErrorBanner message={cohortQuery.error.message} onRetry={() => cohortQuery.refetch()} />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-center text-[11px]">
              <thead>
                <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <th className="py-1.5 pr-2 text-left">Cohort</th>
                  <th className="py-1.5 pr-2 text-right">Size</th>
                  {cohortPivot.cols.map((m) => (
                    <th key={m} className="px-1.5 py-1.5">
                      M+{m}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {cohortPivot.cohorts.map(([month, info]) => (
                  <tr key={month} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-1 pr-2 text-left font-medium">{month.slice(0, 7)}</td>
                    <td className="py-1 pr-2 text-right text-slate-500">{formatInt(info.size)}</td>
                    {cohortPivot.cols.map((m) => {
                      const val = info.cells.get(m);
                      const bg =
                        val === undefined
                          ? ''
                          : val >= 50
                            ? 'bg-[#FF7900] text-white font-semibold'
                            : val >= 1
                              ? 'bg-[#FF7900]/40 text-white'
                              : 'bg-[#FF7900]/15 text-slate-300';
                      return (
                        <td key={m} className={`px-1.5 py-1 ${bg}`}>
                          {val !== undefined ? `${val.toFixed(1)}%` : '—'}
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </ChartCard>
    </div>
  );
}
