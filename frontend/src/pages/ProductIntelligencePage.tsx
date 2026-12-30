import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  Bar,
  BarChart,
  CartesianGrid,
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
  NoticeBanner,
} from '../components/ui/DashboardPrimitives';

export function ProductIntelligencePage() {
  const [level, setLevel] = useState<'category' | 'product'>('category');
  const [sourceItem, setSourceItem] = useState<string>('');

  const recsQuery = useQuery({
    queryKey: ['recommendations', level, sourceItem],
    queryFn: ({ signal }) =>
      apiClient.getRecommendations({ level, source_item: sourceItem || undefined, limit: 10 }, signal),
  });

  const perfQuery = useQuery({
    queryKey: ['model-performance'],
    queryFn: ({ signal }) => apiClient.getModelPerformance(signal),
  });

  const basketEval = (perfQuery.data?.market_basket_metrics as {
    heldout_evaluation?: {
      heldout_queries_all_directions?: number;
      rule_catalog_coverage_pct?: number;
      recommendation_availability_pct?: number;
      rule_only?: { hit_rate_at_5_pct: number; precision_at_5_pct: number; recall_at_5_pct: number };
      popularity_only?: { hit_rate_at_5_pct: number; precision_at_5_pct: number; recall_at_5_pct: number };
      rules_with_fallback?: { hit_rate_at_5_pct: number; precision_at_5_pct: number; recall_at_5_pct: number };
    };
  } | undefined)?.heldout_evaluation;

  return (
    <div className="space-y-6">
      <NoticeBanner>
        <strong>Methodology Disclosure:</strong>{' '}
        {recsQuery.data?.methodology_note ??
          'Non-personalized order-level FP-Growth association rules with popularity-based fallback. Only 0.80% of Olist orders span multiple categories, resulting in 0.0% held-out category Hit Rate@5.'}
      </NoticeBanner>

      <div className="flex flex-wrap items-end gap-4 rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div>
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400">
            Recommendation Level
          </label>
          <select
            value={level}
            onChange={(e) => {
              setLevel(e.target.value as 'category' | 'product');
              setSourceItem('');
            }}
            className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            <option value="category">Category</option>
            <option value="product">Product</option>
          </select>
        </div>

        <div className="min-w-64">
          <label className="block text-xs font-medium text-slate-500 dark:text-slate-400">
            Source Item
          </label>
          <select
            value={sourceItem || recsQuery.data?.source_item || ''}
            onChange={(e) => setSourceItem(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-950"
          >
            {(recsQuery.data?.available_sources ?? []).map((src) => (
              <option key={src} value={src}>
                {src}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <ChartCard
          title="Recommended Items"
          subtitle={`Showing recommendations for ${recsQuery.data?.source_item ?? 'selected item'}`}
        >
          {recsQuery.isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : recsQuery.isError ? (
            <ErrorBanner message={recsQuery.error.message} onRetry={() => recsQuery.refetch()} />
          ) : !recsQuery.data?.recommendations.length ? (
            <EmptyState message="No recommendations available for this selection." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                  <tr>
                    <th className="py-2 pr-2">#</th>
                    <th className="py-2 pr-2">Recommended</th>
                    <th className="py-2 pr-2">Method</th>
                    <th className="py-2 pr-2">Confidence</th>
                    <th className="py-2">Lift</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {recsQuery.data.recommendations.map((r) => (
                    <tr key={r.rank_order}>
                      <td className="py-2 pr-2">{r.rank_order}</td>
                      <td className="py-2 pr-2 font-medium">{r.recommended_item}</td>
                      <td className="py-2 pr-2">
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] ${
                            r.score_type === 'association_rule'
                              ? 'bg-emerald-500/20 text-emerald-400'
                              : 'bg-slate-500/20 text-slate-300'
                          }`}
                        >
                          {r.score_type}
                        </span>
                      </td>
                      <td className="py-2 pr-2">{r.confidence !== null ? r.confidence.toFixed(4) : '—'}</td>
                      <td className="py-2">{r.lift !== null ? r.lift.toFixed(2) : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </ChartCard>

        <ChartCard title="Top Association Rules by Lift">
          {recsQuery.isLoading ? (
            <LoadingSkeleton rows={3} />
          ) : !recsQuery.data?.top_rules.length ? (
            <EmptyState message="No association rules found for this level." />
          ) : (
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={recsQuery.data.top_rules}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" opacity={0.35} />
                  <XAxis dataKey="antecedents" tick={{ fontSize: 10, fill: '#94A3B8' }} />
                  <YAxis tick={{ fontSize: 11, fill: '#94A3B8' }} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0F172A', borderColor: '#334155', color: '#fff' }}
                  />
                  <Bar dataKey="lift" fill="#FF7900" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </ChartCard>
      </div>

      {basketEval?.rule_only && (
        <ChartCard
          title="Held-Out Recommendation Baseline Comparison (All Directions, Zero Leakage)"
          subtitle={`Evaluated on ${basketEval.heldout_queries_all_directions ?? 0} queries | Rule Catalog Coverage: ${basketEval.rule_catalog_coverage_pct ?? 0}% | Recommendation Availability (with fallback): ${basketEval.recommendation_availability_pct ?? 100}%`}
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <tr>
                  <th className="py-2 pr-3">Pipeline</th>
                  <th className="py-2 pr-3">Hit Rate@5</th>
                  <th className="py-2 pr-3">Precision@5</th>
                  <th className="py-2">Recall@5</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {[
                  ['Association Rules Only', basketEval.rule_only],
                  ['Popularity Baseline Only', basketEval.popularity_only],
                  ['Rules + Popularity Fallback (Production)', basketEval.rules_with_fallback],
                ].map(([label, m]) =>
                  m && typeof m !== 'string' ? (
                    <tr key={String(label)}>
                      <td className="py-2 pr-3 font-medium">{String(label)}</td>
                      <td className="py-2 pr-3">{m.hit_rate_at_5_pct.toFixed(2)}%</td>
                      <td className="py-2 pr-3">{m.precision_at_5_pct.toFixed(2)}%</td>
                      <td className="py-2">{m.recall_at_5_pct.toFixed(2)}%</td>
                    </tr>
                  ) : null
                )}
              </tbody>
            </table>
          </div>
        </ChartCard>
      )}
    </div>
  );
}
