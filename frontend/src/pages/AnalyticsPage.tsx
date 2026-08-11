import { useState } from 'react';
import { BarChart3, Wallet, PiggyBank, ShoppingBag } from 'lucide-react';
import { useOrderSummary, useProductHistory, useProducts, useErrorSummary } from '../hooks';
import { formatINR } from '../lib/format';
import { StatCard } from '../components/ui/StatCard';
import { SectionHeader } from '../components/ui/SectionHeader';
import { PriceHistoryChart } from '../components/charts/PriceHistoryChart';
import { ErrorSummaryCard } from '../components/errors/ErrorRow';

export function AnalyticsPage() {
  const { data: products } = useProducts();
  const { data: orders } = useOrderSummary();
  const { data: errors } = useErrorSummary();

  const [selected, setSelected] = useState<string>('');
  const selectedProduct = products?.products.find((p) => `${p.platform}:${p.id}` === selected);
  const history = useProductHistory(selectedProduct?.id ?? '', 30);

  return (
    <div className="space-y-5">
      <SectionHeader title="Analytics" subtitle="Price history, savings and success rates at a glance." />

      {orders && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <StatCard label="Total spent" value={formatINR(orders.total_spent)} icon={<Wallet className="h-5 w-5" />} accent="brand" />
          <StatCard label="Total saved" value={formatINR(orders.total_saved)} icon={<PiggyBank className="h-5 w-5" />} accent="green" />
          <StatCard label="Avg discount" value={`${orders.average_discount}%`} icon={<BarChart3 className="h-5 w-5" />} accent="blue" />
          <StatCard label="Orders placed" value={orders.placed} icon={<ShoppingBag className="h-5 w-5" />} accent="green" />
        </div>
      )}

      {/* Savings by platform */}
      {orders && Object.keys(orders.by_platform).length > 0 && (
        <div className="card p-4">
          <div className="mb-2 text-sm font-semibold">Spend by platform</div>
          <div className="flex h-4 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
            {Object.entries(orders.by_platform).map(([p, v]) => (
              <div
                key={p}
                style={{ width: `${orders.total_spent ? (v.spent / orders.total_spent) * 100 : 0}%` }}
                className={['bg-blue-500', 'bg-amber-500', 'bg-pink-500', 'bg-violet-500'][['flipkart', 'amazon', 'myntra', 'ajio'].indexOf(p)] ?? 'bg-slate-400'}
              />
            ))}
          </div>
          <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-500">
            {Object.entries(orders.by_platform).map(([p, v]) => (
              <span key={p} className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-current text-blue-500" />
                <span className="capitalize">{p}</span> · {v.count} order{v.count === 1 ? '' : 's'} · {formatINR(v.spent)}
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Price history picker */}
      <div className="card p-4">
        <div className="mb-3 flex flex-wrap items-center gap-3">
          <div className="text-sm font-semibold">Price history</div>
          <select value={selected} onChange={(e) => setSelected(e.target.value)} className="input w-auto max-w-xs">
            <option value="">Choose a tracked product…</option>
            {(products?.products ?? []).map((p) => (
              <option key={`${p.platform}:${p.id}`} value={`${p.platform}:${p.id}`}>
                {p.title}
              </option>
            ))}
          </select>
        </div>
        {selectedProduct ? (
          <PriceHistoryChart history={history.data?.history ?? []} maxPrice={selectedProduct.max_price} />
        ) : (
          <p className="py-6 text-center text-sm text-slate-400">Pick a product to see its price trend over the last 30 days.</p>
        )}
      </div>

      <div>
        <SectionHeader title="Checkout reliability" subtitle="7-day window" />
        <ErrorSummaryCard summary={errors} />
      </div>
    </div>
  );
}
