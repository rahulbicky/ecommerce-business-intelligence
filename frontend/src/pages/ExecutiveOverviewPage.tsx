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
import { CheckCircle2, DollarSign, Repeat, ShoppingBag, Users, Wallet } from 'lucide-react';
import { apiClient } from '../api/client';
import {
  ChartCard,
  EmptyState,
  ErrorBanner,
  KpiCard,
  LoadingSkeleton,
  NoticeBanner,
} from '../components/ui/DashboardPrimitives';
import { formatBRL, formatCompactBRL, formatInt, formatPct } from '../utils/format';

const BRAZIL_STATES = [
  '', 'SP', 'RJ', 'MG', 'RS', 'PR', 'SC', 'BA', 'DF', 'ES', 'GO', 'PE', 'CE', 'PA', 'MT', 'MA',
  'MS', 'PB', 'PI', 'RN', 'AL', 'SE', 'TO', 'RO', 'AM', 'AC', 'AP', 'RR',
];

export function ExecutiveOverviewPage() {
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [stateFilter, setStateFilter] = useState('');

  const filters = {
    start_date: startDate || undefined,
    end_date: endDate || undefined,
    state: stateFilter || undefined,
  };

  const kpisQuery = useQuery({
    queryKey: ['executive-kpis', filters],
    queryFn: ({ signal }) => apiClient.getExecutiveKpis(filters, signal),
  });

  const trendsQuery = useQuery({
    queryKey: ['executive-trends', filters],
    queryFn: ({ signal }) => apiClient.getMonthlyTrends(filters, signal),
  });

  const catsQuery = useQuery({
    queryKey: ['executive-categories', filters],
    queryFn: ({ signal }) => apiClient.getTopCategories({ limit: 10, ...filters }, signal),
  });

  const statesQuery = useQuery({
    queryKey: ['executive-states', startDate, endDate],
    queryFn: ({ signal }) =>
      apiClient.getStateRevenue(
        { limit: 10, start_date: startDate || undefined, end_date: endDate || undefined },
        signal
      ),
  });

  return (
    <div className="space-y-6">
      {/* Filters */}
      <div className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div>
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400">
            Start Date
          </label>
          <input
            type="date"
            value={startDate}
            min="2016-09-04"
            max="2018-10-17"
            onChange={(e) => setStartDate(e.target.value)}
            className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400">
            End Date
          </label>
          <input
            type="date"
            value={endDate}
            min="2016-09-04"
            max="2018-10-17"
            onChange={(e) => setEndDate(e.target.value)}
            className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400">
            Customer State
          </label>
          <select
            value={stateFilter}
            onChange={(e) => setStateFilter(e.target.value)}
            className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="">All States</option>
            {BRAZIL_STATES.filter(Boolean).map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>
        </div>
        {(startDate || endDate || stateFilter) && (
          <button
            type="button"
            onClick={() => {
              setStartDate('');
              setEndDate('');
              setStateFilter('');
            }}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
          >
            Reset Filters
          </button>
        )}
      </div>

      {/* KPIs */}
      {kpisQuery.isLoading ? (
        <LoadingSkeleton rows={2} />
      ) : kpisQuery.isError ? (
        <ErrorBanner message={kpisQuery.error.message} onRetry={() => kpisQuery.refetch()} />
      ) : kpisQuery.data ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
          <KpiCard
            label="Total Revenue"
            value={formatBRL(kpisQuery.data.total_revenue)}
            icon={<DollarSign className="h-4 w-4" />}
          />
          <KpiCard
            label="Total Orders"
            value={formatInt(kpisQuery.data.total_orders)}
            icon={<ShoppingBag className="h-4 w-4" />}
          />
          <KpiCard
            label="Unique Customers"
            value={formatInt(kpisQuery.data.unique_customers)}
            icon={<Users className="h-4 w-4" />}
          />
          <KpiCard
            label="Avg Order Value"
            value={formatBRL(kpisQuery.data.aov)}
            icon={<Wallet className="h-4 w-4" />}
          />
          <KpiCard
            label="Repeat Purchase Rate"
            value={formatPct(kpisQuery.data.repeat_purchase_rate)}
            subtext={`${formatInt(kpisQuery.data.repeat_customers)} repeat customers`}
            icon={<Repeat className="h-4 w-4" />}
          />
          <KpiCard
            label="On-Time Delivery"
            value={formatPct(kpisQuery.data.on_time_delivery_pct)}
            subtext={`${kpisQuery.data.avg_delivery_days.toFixed(2)} avg days`}
            icon={<CheckCircle2 className="h-4 w-4" />}
          />
        </div>
      ) : null}

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ChartCard title="Monthly Revenue Trend (BRL)" subtitle="Chronological valid order payments">
          {trendsQuery.isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : trendsQuery.isError ? (
            <ErrorBanner message={trendsQuery.error.message} onRetry={() => trendsQuery.refetch()} />
          ) : !trendsQuery.data?.length ? (
            <EmptyState message="No monthly revenue records match the selected filters." />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={trendsQuery.data}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                  <XAxis dataKey="year_month_str" tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <YAxis tickFormatter={formatCompactBRL} tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <Tooltip
                    formatter={(val: number) => formatBRL(val)}
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                  />
                  <Line type="monotone" dataKey="revenue" stroke="#FF7900" strokeWidth={2.5} dot={{ r: 2.5 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>

        <ChartCard title="Top 10 Product Categories (BRL)" subtitle="Allocated payment revenue">
          {catsQuery.isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : catsQuery.isError ? (
            <ErrorBanner message={catsQuery.error.message} onRetry={() => catsQuery.refetch()} />
          ) : !catsQuery.data?.length ? (
            <EmptyState message="No category data available." />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={[...catsQuery.data].reverse()} layout="vertical" margin={{ left: 30 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                  <XAxis type="number" tickFormatter={formatCompactBRL} tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <YAxis
                    type="category"
                    dataKey="product_category"
                    width={135}
                    tick={{ fontSize: 10, fill: '#94A3B8' }}
                  />
                  <Tooltip
                    formatter={(val: number) => formatBRL(val)}
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                  />
                  <Bar dataKey="revenue" fill="#FF7900" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>
      </div>

      <ChartCard title="Top 10 States by Revenue (BRL)" subtitle="Geographic revenue distribution">
        {statesQuery.isLoading ? (
          <LoadingSkeleton rows={3} />
        ) : statesQuery.isError ? (
          <ErrorBanner message={statesQuery.error.message} onRetry={() => statesQuery.refetch()} />
        ) : !statesQuery.data?.length ? (
          <EmptyState message="No state revenue records found." />
        ) : (
          <div className="h-72 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={statesQuery.data}>
                <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                <XAxis dataKey="customer_state" tick={{ fontSize: 12, fill: '#94A3B8' }} />
                <YAxis tickFormatter={formatCompactBRL} tick={{ fontSize: 11, fill: '#94A3B8' }} />
                <Tooltip
                  formatter={(val: number) => formatBRL(val)}
                  contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                />
                <Bar dataKey="revenue" fill="#38BDF8" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </ChartCard>

      <NoticeBanner>
        <strong>Key Insights:</strong> SP, RJ, and MG generate the majority of revenue;{' '}
        <code>HEALTH_BEAUTY</code> and <code>WATCHES_GIFTS</code> lead category sales, while repeat
        purchase rate sits at 3.04% across 94,990 unique customers.
      </NoticeBanner>
    </div>
  );
}
