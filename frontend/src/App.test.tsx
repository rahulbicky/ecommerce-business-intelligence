import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { vi } from 'vitest';
import App, { queryClient } from './App';
import { apiClient } from './api/client';

describe('E-Commerce Intelligence Platform Frontend', () => {
  beforeEach(() => {
    queryClient.clear();
    vi.restoreAllMocks();
  });

  it('renders Executive Overview KPIs from API and switches pages', async () => {
    vi.spyOn(apiClient, 'getExecutiveKpis').mockResolvedValue({
      total_orders: 98207,
      unique_customers: 94990,
      total_revenue: 15739137.01,
      aov: 160.26,
      repeat_customers: 2888,
      repeat_purchase_rate: 3.04,
      on_time_delivery_pct: 91.89,
      avg_delivery_days: 12.5,
      filters_applied: { start_date: null, end_date: null, state: null },
    });
    vi.spyOn(apiClient, 'getMonthlyTrends').mockResolvedValue([
      { year_month_str: '2018-01', revenue: 1100000, orders: 7000 },
    ]);
    vi.spyOn(apiClient, 'getTopCategories').mockResolvedValue([
      { product_category: 'HEALTH_BEAUTY', revenue: 1400000, orders: 8800, items_sold: 9600 },
    ]);
    vi.spyOn(apiClient, 'getStateRevenue').mockResolvedValue([
      { customer_state: 'SP', revenue: 5900000, orders: 41000, unique_customers: 39000 },
    ]);

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('R$ 15,739,137.01')).toBeInTheDocument();
      expect(screen.getByText('98,207')).toBeInTheDocument();
      expect(screen.getByText('94,990')).toBeInTheDocument();
    });

    // Toggle sidebar collapse & theme
    fireEvent.click(screen.getByLabelText('Collapse sidebar'));
    fireEvent.click(screen.getByLabelText('Toggle color theme'));
    expect(document.documentElement.classList.contains('dark')).toBe(false);
    fireEvent.click(screen.getByLabelText('Toggle color theme'));
    expect(document.documentElement.classList.contains('dark')).toBe(true);
  });

  it('displays error banner with retry when KPI request fails', async () => {
    const spy = vi
      .spyOn(apiClient, 'getExecutiveKpis')
      .mockRejectedValue(new Error('Backend unreachable'));
    vi.spyOn(apiClient, 'getMonthlyTrends').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getTopCategories').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getStateRevenue').mockResolvedValue([]);

    render(<App />);

    await waitFor(
      () => {
        expect(screen.getByRole('alert')).toHaveTextContent('Backend unreachable');
      },
      { timeout: 3000 }
    );
    expect(screen.getByText('Retry')).toBeInTheDocument();
    fireEvent.click(screen.getByText('Retry'));
    expect(spy).toHaveBeenCalled();
  });

  it('navigates to AI Business Assistant and submits a question', async () => {
    vi.spyOn(apiClient, 'getExecutiveKpis').mockRejectedValue(new Error('skip'));
    vi.spyOn(apiClient, 'getMonthlyTrends').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getTopCategories').mockResolvedValue([]);
    vi.spyOn(apiClient, 'getStateRevenue').mockResolvedValue([]);
    vi.spyOn(apiClient, 'askAiAssistant').mockResolvedValue({
      question: 'What is total revenue?',
      intent: 'sql_analytics',
      llm_mode: 'deterministic',
      answer: 'Total revenue is R$ 15,739,137.01.',
      sql_query: 'SELECT SUM(total_payment_value) FROM fact_orders WHERE is_valid_order = 1',
      sql_result: [{ total_revenue: 15739137.01 }],
      chart_spec: null,
      verified: true,
      verification_notes: [],
      workflow_steps: ['router', 'sql_agent', 'verifier'],
      limitations: ['Deterministic offline mode'],
    });

    render(<App />);
    fireEvent.click(screen.getByText('AI Business Assistant'));

    const input = screen.getByPlaceholderText(/Ask about Olist revenue/i);
    fireEvent.change(input, { target: { value: 'What is total revenue?' } });
    fireEvent.click(screen.getByText('Ask'));

    await waitFor(() => {
      expect(screen.getByText(/Total revenue is R\$ 15,739,137.01/i)).toBeInTheDocument();
      expect(screen.getByText(/Mode: Deterministic Offline Mode/i)).toBeInTheDocument();
    });
  });
});
