import { Zap } from 'lucide-react';
import { LightningDeal } from '../../lib/types';
import { formatINR, formatCountdown } from '../../lib/format';
import { PlatformBadge } from '../ui/PlatformBadge';
import { Badge } from '../ui/Badge';
import { BuyButton } from '../product/BuyButton';
import { Link } from 'react-router-dom';

export function DealsGrid({ deals, horizontal = false }: { deals: LightningDeal[]; horizontal?: boolean }) {
  if (!deals.length) return null;
  return (
    <div className={horizontal ? 'flex gap-3 overflow-x-auto pb-2 no-scrollbar' : 'grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3'}>
      {deals.map((d) => (
        <div key={`${d.platform}:${d.product_id}`} className={`card card-hover shrink-0 ${horizontal ? 'w-60' : ''}`}>
          <div className="flex items-start gap-3 p-3">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-lg bg-red-50 text-red-500 dark:bg-red-500/10">
              <Zap className="h-6 w-6" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-1.5">
                <PlatformBadge platform={d.platform} />
                <Badge tone="red" className="font-bold">{d.discount_percent}%</Badge>
              </div>
              <Link to={`/products/${d.platform}/${d.product_id}`} className="mt-1 line-clamp-2 block text-sm font-medium text-slate-800 hover:text-brand-600 dark:text-slate-100 dark:hover:text-brand-400">
                {d.title}
              </Link>
              <div className="mt-1 flex items-center gap-2 text-sm">
                <span className="font-bold text-slate-900 dark:text-white">{formatINR(d.current_price)}</span>
                <span className="text-xs text-slate-400 line-through">{formatINR(d.original_price)}</span>
                <span className="ml-auto inline-flex items-center gap-0.5 text-[11px] font-medium text-red-500">
                  <Zap className="h-3 w-3" /> {formatCountdown(d.time_remaining)}
                </span>
              </div>
              <div className="mt-2 flex items-center gap-2">
                <BuyButton
                  product={{
                    id: d.product_id,
                    platform: d.platform,
                    title: d.title,
                    current_price: d.current_price,
                    original_price: d.original_price,
                    discount_percent: d.discount_percent,
                  }}
                  label="Grab deal"
                  className="flex-1"
                />
                <span className="text-[11px] text-slate-400">{Math.round(d.claim_percent * 100)}% claimed</span>
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
