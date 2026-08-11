import { ShoppingCart } from 'lucide-react';
import { useBuyNow } from '../../hooks';
import { useMonitor } from '../../context/MonitorContext';
import { useToast } from '../../context/ToastContext';
import { Product } from '../../lib/types';
import { Button } from '../ui/Button';

/**
 * Buy a product via /api/approve-buy. Gated on pipeline mode:
 *  - MANUAL_APPROVE / AUTO_BUY → actionable "Buy" (manual approval or direct).
 *  - LIST_ONLY → disabled, with a hint to switch mode in Settings.
 */
export function BuyButton({ product, size, label, className = '' }: { product: Product; size?: string | null; label?: string; className?: string }) {
  const { buyable, mode } = useMonitor();
  const toast = useToast();
  const buy = useBuyNow();

  const onClick = () => {
    if (!buyable) {
      toast.warn(`Pipeline is ${mode}. Switch to Manual or Auto in Settings to buy.`);
      return;
    }
    buy.mutate(
      { platform: product.platform, product_id: product.id, size: size ?? product.size_variant ?? null },
      {
        onSuccess: (res) => {
          if (res.success) toast.success('Order placed! 🎉');
          else toast.error((res.error as string) ?? res.message ?? 'Purchase failed');
        },
        onError: () => toast.error('Could not reach backend'),
      },
    );
  };

  return (
    <Button
      variant="primary"
      size="sm"
      className={className}
      onClick={onClick}
      loading={buy.isPending}
      disabled={!buyable}
      title={buyable ? 'Buy now' : `Buying disabled — mode is ${mode} (change in Settings)`}
    >
      <ShoppingCart className="h-4 w-4" />
      {label ?? 'Buy'}
    </Button>
  );
}
