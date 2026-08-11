import { useState } from 'react';
import { Download } from 'lucide-react';
import { useOrderSummary, useOrders } from '../hooks';
import { OrderSummaryBar } from '../components/order/OrderSummaryBar';
import { OrderCard } from '../components/order/OrderCard';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Button } from '../components/ui/Button';
import { EmptyState } from '../components/ui/EmptyState';
import { RowSkeleton } from '../components/ui/Skeleton';

const TABS: Array<{ key: string; label: string }> = [
  { key: '', label: 'All' },
  { key: 'PLACED', label: 'Placed' },
  { key: 'PENDING', label: 'Pending' },
  { key: 'CANCELLED', label: 'Cancelled' },
  { key: 'FAILED', label: 'Failed' },
];

export function OrdersPage() {
  const [tab, setTab] = useState('');
  const { data, isLoading } = useOrders(tab);
  const { data: summary } = useOrderSummary();

  const exportCsv = () => window.open('/api/orders/export', '_blank');

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Orders"
        subtitle="Every purchase with details — cancel inline while the window is open."
        action={
          <Button variant="outline" size="sm" onClick={exportCsv}>
            <Download className="h-4 w-4" /> Export CSV
          </Button>
        }
      />

      <OrderSummaryBar summary={summary} />

      {/* Status tabs */}
      <div className="flex flex-wrap gap-2">
        {TABS.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`rounded-full px-3.5 py-1.5 text-sm font-medium transition ${
              tab === t.key
                ? 'bg-brand-600 text-white shadow-sm'
                : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {isLoading ? (
        <RowSkeleton rows={4} />
      ) : !data || data.orders.length === 0 ? (
        <EmptyState title={tab ? `No ${tab.toLowerCase()} orders` : 'No orders yet'} subtitle="Buy a product from the Store or Wishlist and it will appear here." />
      ) : (
        <div className="space-y-3">
          {data.orders.map((o) => (
            <OrderCard key={o.order_id} order={o} />
          ))}
        </div>
      )}
    </div>
  );
}
