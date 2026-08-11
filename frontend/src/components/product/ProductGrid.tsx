import { Product } from '../../lib/types';
import { ProductCard } from './ProductCard';
import { ProductGridSkeleton } from '../ui/Skeleton';
import { EmptyState } from '../ui/EmptyState';
import { FilterSortBar } from './FilterSortBar';
import { useFilterSort } from '../../lib/useFilterSort';

/**
 * The core e-commerce product grid. Handles loading / empty / error states,
 * client-side filter/sort on any product array, and the details strip below.
 */
export function ProductGrid({
  products,
  loading,
  error,
  refetch,
  showDetails = true,
  noResultsAction,
}: {
  products: Product[] | undefined;
  loading: boolean;
  error: boolean;
  refetch?: () => void;
  title?: string;
  showDetails?: boolean;
  noResultsAction?: React.ReactNode;
}) {
  const fs = useFilterSort(products);
  const total = products?.length ?? 0;

  if (loading) return <ProductGridSkeleton count={8} />;

  if (error) {
    return (
      <div className="card p-6 text-center">
        <EmptyState
          title="Failed to load products"
          subtitle="Check your connection and try again"
          action={refetch ? <button onClick={refetch} className="text-brand-600 hover:underline">Retry</button> : undefined}
        />
      </div>
    );
  }

  if (!total) {
    return (
      <div className="card p-6">
        <EmptyState
          title="No products yet"
          subtitle="Add products from the Store or track them via wishlist/watchlist"
          action={noResultsAction}
        />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <FilterSortBar fs={fs} total={total} />
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
        {fs.filtered.map((p) => (
          <ProductCard key={`${p.platform}:${p.id}`} product={p} />
        ))}
      </div>
      {showDetails && fs.filtered.length > 0 && <ProductDetailsStrip products={fs.filtered} />}
    </div>
  );
}

function ProductDetailsStrip({ products }: { products: Product[] }) {
  return (
    <div className="card overflow-hidden">
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-900/50">
              <th className="p-3 text-left font-medium text-slate-600 dark:text-slate-400">Product</th>
              <th className="p-3 text-left font-medium text-slate-600 dark:text-slate-400">Platform</th>
              <th className="p-3 text-right font-medium text-slate-600 dark:text-slate-400">Current</th>
              <th className="p-3 text-right font-medium text-slate-600 dark:text-slate-400">Max</th>
              <th className="p-3 text-right font-medium text-slate-600 dark:text-slate-400">Discount</th>
              <th className="p-3 text-left font-medium text-slate-600 dark:text-slate-400">Last Updated</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {products.map((p) => (
              <tr key={`${p.platform}:${p.id}`} className="hover:bg-slate-50/50 dark:hover:bg-slate-800/50">
                <td className="p-3 max-w-xs truncate font-medium text-slate-800 dark:text-slate-100">{p.title}</td>
                <td className="p-3">{p.platform}</td>
                <td className="p-3 text-right font-mono text-slate-900 dark:text-white">{p.current_price != null ? `₹${p.current_price.toLocaleString()}` : '—'}</td>
                <td className="p-3 text-right font-mono text-slate-500 dark:text-slate-400">{p.max_price != null ? `₹${p.max_price.toLocaleString()}` : '—'}</td>
                <td className="p-3 text-right font-medium text-emerald-600 dark:text-emerald-400">{p.discount_percent ? `${p.discount_percent}%` : '—'}</td>
                <td className="p-3 text-slate-500 dark:text-slate-400">{p.added_at ? new Date(p.added_at).toLocaleTimeString('en-IN') : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}