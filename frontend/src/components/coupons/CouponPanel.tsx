import { useState } from 'react';
import { TicketPercent, Check, X, Crown } from 'lucide-react';
import { CouponCatalog, Platform } from '../../lib/types';
import { formatINR } from '../../lib/format';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { useApplyCoupon, useClearCoupons } from '../../hooks';
import { useToast } from '../../context/ToastContext';

export function CouponPanel({ platform, data }: { platform: Platform; data?: CouponCatalog }) {
  const toast = useToast();
  const [code, setCode] = useState('');
  const apply = useApplyCoupon();
  const clear = useClearCoupons();

  if (!data) return null;

  const onApply = () => {
    if (!code.trim()) return;
    apply.mutate(
      { platform, code: code.trim().toUpperCase() },
      {
        onSuccess: (res) => (res.applied ? toast.success('Coupon applied!') : toast.warn(res.error ?? 'Coupon not applicable')),
        onError: () => toast.error('Failed to apply'),
      },
    );
  };

  return (
    <div className="space-y-4">
      {/* Summary */}
      <div className="card grid grid-cols-3 gap-3 p-4 text-center">
        <div>
          <div className="text-xs text-slate-400">Cart total</div>
          <div className="text-lg font-bold text-slate-900 dark:text-white">{formatINR(data.summary.cart_total)}</div>
        </div>
        <div>
          <div className="text-xs text-slate-400">Coupon savings</div>
          <div className="text-lg font-bold text-emerald-600 dark:text-emerald-400">{formatINR(data.summary.coupon_savings)}</div>
        </div>
        <div>
          <div className="text-xs text-slate-400">Final total</div>
          <div className="text-lg font-bold text-slate-900 dark:text-white">{formatINR(data.summary.final_total)}</div>
        </div>
      </div>

      {/* Applied */}
      {data.applied.length > 0 && (
        <div className="card p-4">
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-700 dark:text-slate-200">
            <Check className="h-4 w-4 text-emerald-500" /> Applied coupons
          </div>
          <ul className="space-y-1.5">
            {data.applied.map((c) => (
              <li key={c.code} className="flex items-center justify-between text-sm">
                <span className="font-mono font-semibold text-emerald-600 dark:text-emerald-400">{c.code}</span>
                <span className="text-slate-500">saves {formatINR(c.savings)}</span>
              </li>
            ))}
          </ul>
          <Button variant="outline" size="sm" className="mt-2" onClick={() => clear.mutate({ platform }, { onSuccess: () => toast.info('Coupons cleared') })}>
            <X className="h-4 w-4" /> Clear coupons
          </Button>
        </div>
      )}

      {/* Apply box */}
      <div className="card p-4">
        <div className="label">Apply a coupon</div>
        <div className="flex gap-2">
          <input value={code} onChange={(e) => setCode(e.target.value)} placeholder="e.g. FLAT200" className="input font-mono uppercase" />
          <Button onClick={onApply} loading={apply.isPending}>Apply</Button>
        </div>
      </div>

      {/* Catalog */}
      <div className="card overflow-hidden">
        <div className="flex items-center gap-2 border-b border-slate-100 px-4 py-3 text-sm font-semibold dark:border-slate-800">
          <TicketPercent className="h-4 w-4 text-brand-600" /> Available coupons
        </div>
        <ul className="divide-y divide-slate-100 dark:divide-slate-800">
          {data.catalog.map((c) => (
            <li key={c.code} className={`flex items-center gap-3 p-3 ${!c.applicable ? 'opacity-50' : ''}`}>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-1.5">
                  <span className="font-mono text-sm font-bold text-slate-800 dark:text-slate-100">{c.code}</span>
                  {c.code === data.best_coupon && (
                    <Badge tone="brand"><Crown className="h-3 w-3" /> Best</Badge>
                  )}
                </div>
                <div className="text-xs text-slate-500 dark:text-slate-400">{c.name} · {c.description}</div>
              </div>
              <div className="text-right">
                <div className="text-sm font-semibold text-emerald-600 dark:text-emerald-400">-{formatINR(c.savings)}</div>
                <div className="text-[11px] text-slate-400">min {formatINR(c.min_order)}</div>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
