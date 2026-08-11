import { formatINR, discountOf } from '../../lib/format';

export function PriceTag({ current, original, size = 'md' }: { current?: number | null; original?: number | null; size?: 'sm' | 'md' | 'lg' }) {
  const d = discountOf({ current_price: current, original_price: original });
  const cur = size === 'lg' ? 'text-2xl' : size === 'sm' ? 'text-sm' : 'text-lg';
  const orig = size === 'sm' ? 'text-xs' : 'text-sm';
  return (
    <div className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5">
      <span className={`font-bold text-slate-900 dark:text-white ${cur}`}>{formatINR(current)}</span>
      {original != null && original > 0 && (
        <span className={`text-slate-400 line-through dark:text-slate-500 ${orig}`}>{formatINR(original)}</span>
      )}
      {d > 0 && <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">{d}% off</span>}
    </div>
  );
}
