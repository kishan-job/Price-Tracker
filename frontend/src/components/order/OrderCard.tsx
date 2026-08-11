import { useEffect, useState } from 'react';
import { XCircle, RotateCcw, Truck, CreditCard, Ruler, Clock, Receipt } from 'lucide-react';
import { useCancelOrder } from '../../hooks';
import { useToast } from '../../context/ToastContext';
import { Order } from '../../lib/types';
import { formatCountdown, formatDate, formatINR } from '../../lib/format';
import { PlatformBadge } from '../ui/PlatformBadge';
import { StatusChip } from './StatusChip';
import { Button } from '../ui/Button';
import { ProductImage } from '../product/ProductImage';

function cancelRemainingSeconds(o: Order): number {
  const windowMin = o.cancellation_window_minutes ?? 10;
  const ts = new Date(o.timestamp).getTime();
  if (Number.isNaN(ts)) return 0;
  return Math.max(0, Math.floor(windowMin * 60 - (Date.now() - ts) / 1000));
}

/**
 * Order card with full detail + INLINE cancel: Cancel button with live
 * window countdown, refund info on cancelled orders, fulfilment timeline.
 */
export function OrderCard({ order }: { order: Order }) {
  const toast = useToast();
  const cancel = useCancelOrder();
  const [seconds, setSeconds] = useState(() => cancelRemainingSeconds(order));

  const canCancel = order.status === 'PLACED' && order.cancellable !== false;

  useEffect(() => {
    if (!canCancel) return;
    const iv = setInterval(() => setSeconds(cancelRemainingSeconds(order)), 1000);
    return () => clearInterval(iv);
  }, [order, canCancel]);

  const onCancel = () => {
    cancel.mutate(order.order_id, {
      onSuccess: () => toast.success('Order cancelled'),
      onError: () => toast.error('Cancel failed'),
    });
  };

  return (
    <div className="card overflow-hidden">
      <div className="flex flex-col gap-4 p-4 sm:flex-row">
        <div className="flex shrink-0 items-start gap-4">
          <div className="h-20 w-20 shrink-0 overflow-hidden rounded-lg bg-slate-100 dark:bg-slate-800">
            <ProductImage product={{ id: order.product_id ?? '', platform: order.platform, title: order.product_name, image_url: order.image_url }} className="h-full w-full" />
          </div>
          <div className="space-y-1.5 sm:hidden">
            <PlatformBadge platform={order.platform} />
            <StatusChip status={order.status} />
          </div>
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-semibold text-slate-900 dark:text-white">{order.product_name}</h3>
            <span className="hidden sm:inline"><StatusChip status={order.status} /></span>
          </div>
          <div className="mt-0.5 hidden items-center gap-2 text-xs text-slate-400 sm:flex">
            <PlatformBadge platform={order.platform} />
            <span>{order.order_id}</span>
            <span>·</span>
            <span>{formatDate(order.timestamp)}</span>
          </div>

          <div className="mt-2.5 flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
            <span className="font-bold text-slate-900 dark:text-white">{formatINR(order.purchase_price)}</span>
            {order.original_price != null && order.original_price > 0 && (
              <>
                <span className="text-slate-400 line-through">{formatINR(order.original_price)}</span>
                <span className="font-semibold text-emerald-600 dark:text-emerald-400">{order.discount_percent}% off</span>
              </>
            )}
            {order.size_variant && (
              <span className="inline-flex items-center gap-1 text-slate-500 dark:text-slate-400">
                <Ruler className="h-3.5 w-3.5" /> {order.size_variant}
              </span>
            )}
            {order.payment_method && (
              <span className="inline-flex items-center gap-1 text-slate-500 dark:text-slate-400">
                <CreditCard className="h-3.5 w-3.5" /> {order.payment_method}
              </span>
            )}
            {order.delivery_estimate && (
              <span className="inline-flex items-center gap-1 text-slate-500 dark:text-slate-400">
                <Truck className="h-3.5 w-3.5" /> {order.delivery_estimate}
              </span>
            )}
          </div>

          {order.notes && order.notes.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {order.notes.map((n) => (
                <span key={n} className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-500 dark:bg-slate-800 dark:text-slate-400">{n}</span>
              ))}
            </div>
          )}
        </div>

        {/* Right: actions */}
        <div className="flex shrink-0 flex-col items-end justify-between gap-3 sm:min-w-[180px]">
          {canCancel && (
            <div className="flex w-full flex-col items-end gap-1.5">
              <div className={`inline-flex items-center gap-1.5 text-xs font-medium ${seconds > 0 ? 'text-amber-600 dark:text-amber-400' : 'text-slate-400'}`}>
                <Clock className="h-3.5 w-3.5" />
                {seconds > 0 ? `Cancel in ${formatCountdown(seconds)}` : 'Window closed'}
              </div>
              <Button variant="outline" size="sm" onClick={onCancel} loading={cancel.isPending} disabled={seconds <= 0} className="w-full border-red-200 text-red-600 hover:bg-red-50 dark:border-red-900 dark:text-red-400 dark:hover:bg-red-500/10">
                <XCircle className="h-4 w-4" /> Cancel order
              </Button>
            </div>
          )}

          {order.status === 'CANCELLED' && (
            <div className="w-full rounded-lg bg-slate-50 p-2.5 text-xs dark:bg-slate-800/60">
              <div className="flex items-center gap-1.5 font-medium text-slate-600 dark:text-slate-300">
                <RotateCcw className="h-3.5 w-3.5" /> Refund
              </div>
              {order.refund_amount != null ? (
                <div className="mt-1 font-semibold text-emerald-600 dark:text-emerald-400">{formatINR(order.refund_amount)}</div>
              ) : (
                <div className="mt-1 text-slate-500">{order.refund_note ?? '—'}</div>
              )}
            </div>
          )}

          {order.status === 'FAILED' && (
            <div className="w-full rounded-lg bg-red-50 p-2.5 text-xs text-red-600 dark:bg-red-500/10 dark:text-red-400">
              <Receipt className="mb-1 inline h-3.5 w-3.5" /> Purchase failed — see Failed Log for details.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
