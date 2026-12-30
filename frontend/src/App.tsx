import { useEffect, useState } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import {
  BarChart3,
  Bot,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Menu,
  Moon,
  ShoppingBasket,
  Sun,
  TrendingUp,
  Truck,
  Users,
} from 'lucide-react';
import { ExecutiveOverviewPage } from './pages/ExecutiveOverviewPage';
import { CustomerIntelligencePage } from './pages/CustomerIntelligencePage';
import { RevenueForecastingPage } from './pages/RevenueForecastingPage';
import { ProductIntelligencePage } from './pages/ProductIntelligencePage';
import { SellerDeliveryPage } from './pages/SellerDeliveryPage';
import { AiAssistantPage } from './pages/AiAssistantPage';
import { ModelPerformancePage } from './pages/ModelPerformancePage';

type PageId =
  | 'executive'
  | 'customers'
  | 'forecasting'
  | 'products'
  | 'sellers'
  | 'ai'
  | 'models';

const NAV_ITEMS: Array<{ id: PageId; label: string; icon: typeof BarChart3 }> = [
  { id: 'executive', label: 'Executive Overview', icon: BarChart3 },
  { id: 'customers', label: 'Customer Intelligence', icon: Users },
  { id: 'forecasting', label: 'Revenue Forecasting', icon: TrendingUp },
  { id: 'products', label: 'Product Recommendations', icon: ShoppingBasket },
  { id: 'sellers', label: 'Seller & Delivery', icon: Truck },
  { id: 'ai', label: 'AI Business Assistant', icon: Bot },
  { id: 'models', label: 'Model Performance', icon: Cpu },
];

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export function DashboardShell() {
  const [activePage, setActivePage] = useState<PageId>('executive');
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [dark, setDark] = useState(true);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
  }, [dark]);

  const currentNav = NAV_ITEMS.find((n) => n.id === activePage) ?? NAV_ITEMS[0];

  return (
    <div className="flex min-h-screen bg-slate-100 text-slate-900 dark:bg-[#0F172A] dark:text-white">
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-20 bg-black/50 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        aria-label="Primary Navigation"
        className={`fixed inset-y-0 left-0 z-30 flex flex-col border-r border-slate-200 bg-white transition-all dark:border-slate-800 dark:bg-[#1E293B] lg:static ${
          collapsed ? 'w-16' : 'w-64'
        } ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-4 dark:border-slate-800">
          {!collapsed && (
            <span className="truncate text-sm font-bold tracking-wide text-[#FF7900]">
              OLIST BI PLATFORM
            </span>
          )}
          <button
            type="button"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => setCollapsed((c) => !c)}
            className="hidden rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:inline-flex"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-2">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activePage === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? 'page' : undefined}
                onClick={() => {
                  setActivePage(item.id);
                  setMobileOpen(false);
                }}
                className={`flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-xs font-medium transition-colors ${
                  active
                    ? 'bg-[#FF7900] text-white'
                    : 'text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-200 p-3 dark:border-slate-800">
          <button
            type="button"
            aria-label="Toggle color theme"
            onClick={() => setDark((d) => !d)}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-300 px-3 py-2 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
          >
            {dark ? <Sun className="h-4 w-4 text-[#FF7900]" /> : <Moon className="h-4 w-4" />}
            {!collapsed && <span>{dark ? 'Light Mode' : 'Dark Mode'}</span>}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 dark:border-slate-800 dark:bg-[#1E293B] sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Open navigation menu"
              onClick={() => setMobileOpen(true)}
              className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div>
              <h1 className="text-base font-bold sm:text-lg">{currentNav.label}</h1>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                AI-Powered E-Commerce Intelligence Platform (FastAPI + MySQL)
              </p>
            </div>
          </div>
          <span className="hidden rounded-full border border-[#FF7900]/40 bg-[#FF7900]/10 px-3 py-1 text-xs font-medium text-[#FF7900] sm:inline-block">
            Olist Historical Dataset (2016–2018)
          </span>
        </header>

        <main className="flex-1 p-4 sm:p-6">
          {activePage === 'executive' && <ExecutiveOverviewPage />}
          {activePage === 'customers' && <CustomerIntelligencePage />}
          {activePage === 'forecasting' && <RevenueForecastingPage />}
          {activePage === 'products' && <ProductIntelligencePage />}
          {activePage === 'sellers' && <SellerDeliveryPage />}
          {activePage === 'ai' && <AiAssistantPage />}
          {activePage === 'models' && <ModelPerformancePage />}
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <DashboardShell />
    </QueryClientProvider>
  );
}
