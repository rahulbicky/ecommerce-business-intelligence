import { useEffect, useRef, useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Bot, ChevronDown, Clock, Loader2, Send, ShieldCheck, Trash2 } from 'lucide-react';
import { apiClient } from '../api/client';
import { ChartCard, ErrorBanner, NoticeBanner } from '../components/ui/DashboardPrimitives';
import { MarkdownRenderer } from '../components/ui/MarkdownRenderer';
import type { AIQueryResponse, ChatTurn } from '../types/api';

const SUGGESTED_QUESTIONS = [
  'What is the total historical revenue?',
  'Which product category generates the highest revenue?',
  'Which states generate the highest revenue?',
  'What percentage of orders are delivered late?',
  'How can we improve repeat purchases?',
  'What is the forecasted revenue for the next 30 days?',
  'Which products are frequently purchased together?',
];

const CONVERSATIONAL_RE =
  /^(hi+|hii+|hello+|helo+|hey+|namaste|how\s+are|who\s+are|what\s+can|thank|thx|shukriya|bye|kaise\s+ho|i\s+have\s+a\s+question|help|ok)/i;

export function AiAssistantPage() {
  const [input, setInput] = useState('');
  const [lastSubmitted, setLastSubmitted] = useState('');
  const [history, setHistory] = useState<ChatTurn[]>([]);
  const [latestResponse, setLatestResponse] = useState<AIQueryResponse | null>(null);
  const chatEndRef = useRef<HTMLDivElement | null>(null);

  const isConversationalPending = CONVERSATIONAL_RE.test(lastSubmitted.trim());

  const mutation = useMutation({
    mutationFn: (question: string) => apiClient.askAiAssistant({ question, history }),
    onSuccess: (data) => {
      setHistory((prev) => [
        ...prev,
        { role: 'user', content: data.question },
        { role: 'assistant', content: data.answer },
      ]);
      setLatestResponse(data);
      setInput('');
    },
  });

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [history, mutation.isPending]);

  const submitQuestion = (q: string) => {
    const trimmed = q.trim();
    if (trimmed.length < 2 || mutation.isPending) return;
    setLastSubmitted(trimmed);
    mutation.mutate(trimmed);
  };

  return (
    <div className="space-y-6">
      <NoticeBanner>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-[#FF7900]" />
            <strong>LangGraph Multi-Agent Assistant</strong> — Protected by SQLGlot AST validation &
            read-only MySQL permissions.
          </span>
          {latestResponse && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-slate-900 px-2.5 py-0.5 text-[11px] font-semibold text-[#FF7900]">
                Mode:{' '}
                {latestResponse.llm_mode === 'groq'
                  ? 'Groq Cloud LLM'
                  : latestResponse.llm_mode === 'router'
                    ? 'Router (No LLM)'
                    : 'Deterministic Offline Mode'}
              </span>
              <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] text-slate-200">
                Intent: {latestResponse.intent}
              </span>
              {latestResponse.llm_calls !== undefined && (
                <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] text-slate-200">
                  LLM Calls: {latestResponse.llm_calls}
                </span>
              )}
              {latestResponse.latency_ms !== undefined && (
                <span className="inline-flex items-center gap-1 rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] text-slate-200">
                  <Clock className="h-3 w-3 text-[#FF7900]" />
                  {latestResponse.latency_ms.toFixed(0)} ms
                </span>
              )}
            </div>
          )}
        </div>
      </NoticeBanner>

      {/* Suggested Questions */}
      <div className="flex flex-wrap gap-2">
        {SUGGESTED_QUESTIONS.map((q) => (
          <button
            key={q}
            type="button"
            disabled={mutation.isPending}
            onClick={() => submitQuestion(q)}
            className="rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:border-[#FF7900] hover:text-[#FF7900] disabled:opacity-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Chat & Input */}
      <ChartCard
        title="Ask a Business Question"
        actions={
          history.length > 0 && (
            <button
              type="button"
              onClick={() => {
                setHistory([]);
                setLatestResponse(null);
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1 text-xs hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Reset
            </button>
          )
        }
      >
        <div className="mb-4 max-h-96 space-y-3 overflow-y-auto pr-1">
          {history.length === 0 && !mutation.isPending ? (
            <div className="flex items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
              <Bot className="h-4 w-4 text-[#FF7900]" />
              <span>Select a suggested question or type your own query below.</span>
            </div>
          ) : (
            history.map((turn, idx) => (
              <div
                key={idx}
                className={`rounded-xl p-3.5 text-sm ${
                  turn.role === 'user'
                    ? 'ml-10 bg-[#FF7900]/15 text-slate-900 dark:text-white'
                    : 'mr-10 border border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-950'
                }`}
              >
                <div className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                  {turn.role === 'user' ? 'You' : 'AI Analytics Assistant'}
                </div>
                {turn.role === 'assistant' ? (
                  <MarkdownRenderer content={turn.content} />
                ) : (
                  <div className="whitespace-pre-wrap">{turn.content}</div>
                )}
              </div>
            ))
          )}
          {mutation.isPending && (
            <div className="mr-10 flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-950 dark:text-slate-300">
              <Loader2 className="h-4 w-4 animate-spin text-[#FF7900]" />
              <span>
                {isConversationalPending
                  ? 'Preparing response...'
                  : 'Analyzing question and querying analytics warehouse...'}
              </span>
            </div>
          )}
          <div ref={chatEndRef} />
        </div>

        {mutation.isError && (
          <div className="mb-3">
            <ErrorBanner
              message={mutation.error.message}
              onRetry={lastSubmitted ? () => submitQuestion(lastSubmitted) : undefined}
            />
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitQuestion(input);
          }}
          className="flex gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about Olist revenue, categories, customers, forecasts, or recommendations..."
            className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <button
            type="submit"
            disabled={mutation.isPending || input.trim().length < 2}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[#FF7900] px-4 py-2 text-sm font-medium text-white hover:bg-[#e56d00] disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            {mutation.isPending ? 'Thinking...' : 'Ask'}
          </button>
        </form>
      </ChartCard>

      {/* Expandable Evidence: SQL + Result Table */}
      {latestResponse && (latestResponse.sql_query || latestResponse.sql_result.length > 0) && (
        <div className="space-y-3">
          {latestResponse.sql_query && (
            <details className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <summary className="flex cursor-pointer items-center justify-between text-xs font-semibold text-slate-700 dark:text-slate-200">
                <span>
                  Generated SQL & Verification ({latestResponse.verified ? 'Verified' : 'Unverified'})
                </span>
                <ChevronDown className="h-4 w-4" />
              </summary>
              <div className="mt-3 space-y-2">
                <pre className="overflow-x-auto rounded-lg bg-slate-950 p-3 text-xs text-emerald-300">
                  {latestResponse.sql_query}
                </pre>
                {latestResponse.limitations.length > 0 && (
                  <ul className="list-disc space-y-1 pl-4 text-xs text-amber-500">
                    {latestResponse.limitations.map((lim, i) => (
                      <li key={i}>{lim}</li>
                    ))}
                  </ul>
                )}
              </div>
            </details>
          )}

          {latestResponse.sql_result.length > 0 && (
            <details className="rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
              <summary className="flex cursor-pointer items-center justify-between text-xs font-semibold text-slate-700 dark:text-slate-200">
                <span>Query Result Data ({latestResponse.sql_result.length} rows)</span>
                <ChevronDown className="h-4 w-4" />
              </summary>
              <div className="mt-3 max-h-64 overflow-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                    <tr>
                      {Object.keys(latestResponse.sql_result[0]).map((col) => (
                        <th key={col} className="py-1.5 pr-3">
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {latestResponse.sql_result.slice(0, 20).map((row, idx) => (
                      <tr key={idx}>
                        {Object.values(row).map((val, cIdx) => (
                          <td key={cIdx} className="py-1.5 pr-3">
                            {String(val ?? '—')}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
        </div>
      )}
    </div>
  );
}
