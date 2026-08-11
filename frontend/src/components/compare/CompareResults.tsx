import { Crown, ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import { CompareResult } from '../../lib/types';
import { formatINR } from '../../lib/format';
import { PlatformBadge } from '../ui/PlatformBadge';
import { Badge } from '../ui/Badge';
import { BuyButton } from '../product/BuyButton';
import { ProductImage } from '../product/ProductImage';

/** Cross-platform comparison rows — each group shows every platform's offer with a Best-price badge. */
export function CompareResults({ result }: { result: CompareResult }) {
  if (!result.count) {
    return (
      <p className="py-8 text-center text-sm text-slate-500">
        No matches for “{result.query}”. Try a different product name.
      </p>
    );
  }

  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-500 dark:text-slate-400">
        {result.count} match{result.count === 1 ? '' : 'es'} for <span className="font-semibold text-slate-800 dark:text-slate-100">“{result.query}”</span>
      </p>

      {result.groups.map((g) => (
        <div key={g.key} className="card overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3 dark:border-slate-800">
            <div className="min-w-0">
              <h3 className="truncate font-semibold text-slate-900 dark:text-white">{g.items[0]?.title}</h3>
              <div className="text-xs text-slate-400">{g.items.length} platform{g.items.length === 1 ? '' : 's'} · grouped by title</div>
            </div>
            {g.best && (
              <Badge tone="brand" className="shrink-0">
                <Crown className="h-3 w-3" /> Best {formatINR(g.best.price)}
              </Badge>
            )}
          </div>

          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {g.items.map((item) => {
              const isBest = g.best && item.platform === g.best.platform && item.current_price === g.best.price;
              return (
                <div key={`${item.platform}:${item.id}`} className={`flex items-center gap-4 p-3 ${isBest ? 'bg-brand-50/60 dark:bg-brand-500/5' : ''}`}>
                  <div className="h-14 w-14 shrink-0 overflow-hidden rounded-lg bg-slate-100 dark:bg-slate-800">
                    <ProductImage product={item} className="h-full w-full" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <PlatformBadge platform={item.platform} />
                      {isBest && <Badge tone="green">Best price</Badge>}
                      {item.in_stock === false && <Badge tone="red">Out of stock</Badge>}
                      <Link to={`/products/${item.platform}/${item.id}`} className="ml-auto inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline dark:text-brand-400">
                        Details <ExternalLink className="h-3 w-3" />
                      </Link>
                    </div>
                    <div className="mt-1 flex items-center gap-2 text-sm">
                      <span className="font-bold text-slate-900 dark:text-white">{formatINR(item.current_price)}</span>
                      {item.original_price != null && item.original_price > 0 && (
                        <span className="text-xs text-slate-400 line-through">{formatINR(item.original_price)}</span>
                      )}
                      {item.discount_percent ? (
                        <span className="text-xs font-semibold text-emerald-600 dark:text-emerald-400">{item.discount_percent}% off</span>
                      ) : null}
                    </div>
                  </div>
                  <BuyButton product={item} size={item.size_variant} label="Buy" />
                </div>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}
