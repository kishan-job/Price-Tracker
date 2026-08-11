import { Search, SlidersHorizontal, X } from 'lucide-react';
import { useFilterSort } from '../../lib/useFilterSort';
import { titleCase } from '../../lib/format';
import { Button } from '../ui/Button';

type Fs = ReturnType<typeof useFilterSort>;

const SORTS: { key: Fs['state']['sort']; label: string }[] = [
  { key: 'featured', label: 'Featured' },
  { key: 'price-asc', label: 'Price: Low → High' },
  { key: 'price-desc', label: 'Price: High → Low' },
  { key: 'discount', label: 'Best Discount' },
  { key: 'newest', label: 'Newest' },
];

/**
 * Filter/sort bar for ANY product list — tracked products, live search
 * results, and catalog browse. Instant client-side, no round-trip.
 */
export function FilterSortBar({ fs, total, className = '' }: { fs: Fs; total: number; className?: string }) {
  const { state, set, reset, options, activeCount } = fs;

  const select = (value: string, key: 'platform' | 'category' | 'brand') => set({ [key]: value });

  return (
    <div className={`card p-3 ${className}`}>
      <div className="flex flex-wrap items-center gap-3">
        {/* Keyword */}
        <div className="relative min-w-[180px] flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            value={state.q}
            onChange={(e) => set({ q: e.target.value })}
            placeholder="Filter by title, brand…"
            className="input pl-8"
          />
        </div>

        {/* Dropdowns */}
        <select value={state.platform} onChange={(e) => select(e.target.value, 'platform')} className="input w-auto">
          <option value="all">All platforms</option>
          {options.platforms.map((p) => (
            <option key={p} value={p}>
              {titleCase(p)}
            </option>
          ))}
        </select>

        <select value={state.category} onChange={(e) => select(e.target.value, 'category')} className="input w-auto">
          <option value="all">All categories</option>
          {options.categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>

        <select value={state.brand} onChange={(e) => select(e.target.value, 'brand')} className="input w-auto">
          <option value="all">All brands</option>
          {options.brands.map((b) => (
            <option key={b} value={b}>
              {b}
            </option>
          ))}
        </select>

        {/* Price / discount */}
        <div className="flex items-center gap-2">
          <div className="relative">
            <span className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-xs font-medium text-slate-400">₹</span>
            <input
              value={state.maxPrice}
              onChange={(e) => set({ maxPrice: e.target.value.replace(/[^\d]/g, '') })}
              placeholder="Max ₹"
              inputMode="numeric"
              className="input w-28 pl-7"
            />
          </div>
          <div className="relative">
            <span className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-xs font-medium text-slate-400">%</span>
            <input
              value={state.minDiscount}
              onChange={(e) => set({ minDiscount: e.target.value.replace(/[^\d]/g, '') })}
              placeholder="Min %"
              inputMode="numeric"
              className="input w-24 pl-7"
            />
          </div>
        </div>

        <label className="flex cursor-pointer items-center gap-1.5 text-sm text-slate-600 dark:text-slate-300">
          <input
            type="checkbox"
            checked={state.inStockOnly}
            onChange={(e) => set({ inStockOnly: e.target.checked })}
            className="h-4 w-4 rounded accent-brand-600"
          />
          In stock
        </label>

        {/* Sort */}
        <div className="ml-auto flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-slate-400" />
          <select value={state.sort} onChange={(e) => set({ sort: e.target.value as Fs['state']['sort'] })} className="input w-auto">
            {SORTS.map((s) => (
              <option key={s.key} value={s.key}>
                {s.label}
              </option>
            ))}
          </select>
        </div>

        {activeCount > 0 && (
          <Button variant="ghost" size="sm" onClick={reset} className="text-slate-500">
            <X className="h-4 w-4" /> Clear ({activeCount})
          </Button>
        )}
      </div>

      <div className="mt-2 text-xs text-slate-500 dark:text-slate-400">
        Showing <span className="font-semibold text-slate-700 dark:text-slate-200">{fs.filtered.length}</span> of {total} product
        {total === 1 ? '' : 's'}
        {activeCount > 0 && (
          <span className="ml-1 text-brand-600 dark:text-brand-400">· {activeCount} filter{activeCount === 1 ? '' : 's'} active</span>
        )}
      </div>
    </div>
  );
}
