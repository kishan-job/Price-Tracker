import { useMemo } from 'react';
import { Star } from 'lucide-react';
import { useAddWishlist, useRemoveWishlist, useWishlist } from '../../hooks';
import { useToast } from '../../context/ToastContext';
import { Product } from '../../lib/types';

/** Star toggle on product cards — filled when already wishlisted. */
export function WishlistButton({ product, className = '' }: { product: Product; className?: string }) {
  const toast = useToast();
  const wishlist = useWishlist();
  const add = useAddWishlist();
  const remove = useRemoveWishlist();

  const key = `${product.platform}:${product.id}`;
  const isWished = useMemo(
    () => wishlist.data?.wishlist.some((w) => `${w.platform}:${w.id}` === key) ?? false,
    [wishlist.data, key],
  );

  const toggle = () => {
    if (isWished) {
      remove.mutate(
        { platform: product.platform, product_id: product.id },
        {
          onSuccess: () => toast.success('Removed from wishlist'),
          onError: () => toast.error('Failed to remove'),
        },
      );
    } else {
      add.mutate(
        { platform: product.platform, product_id: product.id },
        {
          onSuccess: () => toast.success('Added to wishlist ⭐'),
          onError: () => toast.error('Failed to add'),
        },
      );
    }
  };

  const loading = add.isPending || remove.isPending;

  return (
    <button
      onClick={toggle}
      disabled={loading}
      title={isWished ? 'Remove from wishlist' : 'Add to wishlist'}
      className={`flex h-8 w-8 items-center justify-center rounded-full transition ${
        isWished
          ? 'bg-amber-100 text-amber-500 dark:bg-amber-500/20'
          : 'bg-white/90 text-slate-400 hover:text-amber-500 dark:bg-slate-800/90'
      } ${className}`}
    >
      <Star className={`h-[18px] w-[18px] ${isWished ? 'fill-amber-500' : ''}`} />
    </button>
  );
}
