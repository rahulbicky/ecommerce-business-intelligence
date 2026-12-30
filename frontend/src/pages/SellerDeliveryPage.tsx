import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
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
import { formatBRL, formatCompactBRL, formatInt } from '../utils/format';

const PIE_COLORS = ['#FF7900', '#38BDF8', '#22C55E', '#A855F7', '#F43F5E'];

export function SellerDeliveryPage() {
  const [stateFilter, setStateFilter] = useState('');

  const sellersQuery = useQuery({
    queryKey: ['sellers-perf', stateFilter],
    queryFn: ({ signal }) =>
      apiClient.getSellerPerformance({ limit: 10, state: stateFilter || undefined }, signal),
  });

  const slaQuery = useQuery({
    queryKey: ['delivery-sla', stateFilter],
    queryFn: ({ signal }) =>
      apiClient.getDeliverySla({ limit: 15, state: stateFilter || undefined }, signal),
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <label className="text-xs font-medium text-slate-500 dark:text-slate-400">
          Filter by State:
        </label>
        <select
          value={stateFilter}
          onChange={(e) => setStateFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
        >
          <option value="">All States</option>
          {['SP', 'RJ', 'MG', 'RS', 'PR', 'SC', 'BA', 'DF', 'GO', 'PE'].map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ChartCard title="Top 10 Sellers by Allocated Revenue (BRL)">
          {sellersQuery.isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : sellersQuery.isError ? (
            <ErrorBanner message={sellersQuery.error.message} onRetry={() => sellersQuery.refetch()} />
          ) : !sellersQuery.data?.length ? (
            <EmptyState message="No seller records found for this state." />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={sellersQuery.data}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                  <XAxis
                    dataKey="seller_id"
                    tickFormatter={(v: string) => `${v.slice(0, 6)}…`}
                    tick={{ fontSize: 10, fill: '#94A3B8' }}
                  />
                  <YAxis tickFormatter={formatCompactBRL} tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <Tooltip
                    formatter={(val: number) => formatBRL(val)}
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                  />
                  <Bar dataKey="revenue" fill="#FF7900" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard title="Revenue by Payment Method">
          {slaQuery.isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : slaQuery.isError ? (
            <ErrorBanner message={slaQuery.error.message} onRetry={() => slaQuery.refetch()} />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={slaQuery.data?.payment_methods ?? []}
                    dataKey="total_value"
                    nameKey="payment_type"
                    cx="50%"
                    cy="50%"
                    innerRadius={55}
                    outerRadius={95}
                  >
                    {(slaQuery.data?.payment_methods ?? []).map((_, idx) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip
                    formatter={(val: number) => formatBRL(val)}
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>
      </div>

      <ChartCard title="Late Delivery Rate (%) & Avg Duration by Customer State">
        {slaQuery.isLoading ? (
          <LoadingSkeleton rows={3} />
        ) : slaQuery.isError ? (
          <ErrorBanner message={slaQuery.error.message} onRetry={() => slaQuery.refetch()} />
        ) : !slaQuery.data?.delivery_by_state.length ? (
          <EmptyState message="No delivery SLA data available." />
        ) : (
          <>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={slaQuery.data.delivery_by_state}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                  <XAxis dataKey="customer_state" tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <YAxis tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <Tooltip
                    formatter={(val: number) => `${val.toFixed(2)}%`}
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                  />
                  <Bar dataKey="late_delivery_pct" fill="#EF4444" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <tr>
                    <th className="py-2 pr-3">State</th>
                    <th className="py-2 pr-3">Delivered Orders</th>
                    <th className="py-2 pr-3">Avg Delivery Days</th>
                    <th className="py-2">Late Delivery %</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {slaQuery.data.delivery_by_state.map((row) => (
                    <tr key={row.customer_state}>
                      <td className="py-2 pr-3 font-medium">{row.customer_state}</td>
                      <td className="py-2 pr-3">{formatInt(row.delivered_orders)}</td>
                      <td className="py-2 pr-3">{row.avg_delivery_days.toFixed(2)} days</td>
                      <td className="py-2">{row.late_delivery_pct.toFixed(2)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </ChartCard>
    </div>
  );
}
