import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Trash2, Zap, PackageX } from 'lucide-react';
import { useRemoveProduct } from '../../hooks';
import { useToast } from '../../context/ToastContext';
import { Product } from '../../lib/types';
import { clampTitle, discountOf, formatCountdown, formatINR } from '../../lib/format';
import { PlatformBadge } from '../ui/PlatformBadge';
import { PriceTag } from '../ui/PriceTag';
import { BuyButton } from './BuyButton';
import { WishlistButton } from './WishlistButton';
import { ProductImage } from './ProductImage';

/**
 * E-commerce style product card. Image top, discount badge, wishlist star,
 * title/brand, price, Buy + Remove actions. Whole card links to detail page.
 */
export function ProductCard({ product }: { product: Product }) {
  const navigate = useNavigate();
  const toast = useToast();
  const remove = useRemoveProduct();
  const [confirming, setConfirming] = useState(false);
  const timer = useRef<number | null>(null);

  useEffect(() => () => {
    if (timer.current) window.clearTimeout(timer.current);
  }, []);

  const d = discountOf(product);
  const outOfStock = product.in_stock === false;

  const onRemove = (e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirming) {
      setConfirming(true);
      timer.current = window.setTimeout(() => setConfirming(false), 3000);
      return;
    }
    if (timer.current) window.clearTimeout(timer.current);
    remove.mutate(
      { id: product.id, platform: product.platform },
      {
        onSuccess: () => toast.success('Product removed'),
        onError: () => toast.error('Remove failed'),
      },
    );
    setConfirming(false);
  };

  return (
    <article
      onClick={() => navigate(`/products/${product.platform}/${product.id}`)}
      className="card card-hover group cursor-pointer overflow-hidden"
    >
      {/* Image */}
      <div className="relative aspect-square w-full overflow-hidden bg-slate-100 dark:bg-slate-800">
        <ProductImage product={product} className="h-full w-full" />
        <div className="absolute left-2 top-2">
          <PlatformBadge platform={product.platform} />
        </div>
        {d > 0 && (
          <span className="absolute left-2 bottom-2 rounded bg-brand-600 px-1.5 py-0.5 text-[11px] font-bold text-white shadow">
            {d}% OFF
          </span>
        )}
        {product.lightning_deal && (
          <span className="absolute right-2 bottom-2 inline-flex items-center gap-1 rounded bg-red-600 px-1.5 py-0.5 text-[10px] font-semibold text-white shadow">
            <Zap className="h-3 w-3" /> {formatCountdown(product.time_remaining)}
          </span>
        )}
        <div className="absolute right-2 top-2">
          <WishlistButton product={product} />
        </div>
        {outOfStock && (
          <div className="absolute inset-0 flex items-center justify-center bg-slate-900/60 backdrop-blur-[1px]">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/95 px-3 py-1 text-xs font-semibold text-slate-800">
              <PackageX className="h-3.5 w-3.5" /> Out of stock
            </span>
          </div>
        )}
      </div>

      {/* Body */}
      <div className="p-3.5">
        <div className="mb-0.5 flex items-center gap-1.5 text-[11px] text-slate-400 dark:text-slate-500">
          {product.brand && <span className="font-medium text-slate-500 dark:text-slate-400">{product.brand}</span>}
          {product.category && (
            <>
              <span>·</span>
              <span>{product.category}</span>
            </>
          )}
        </div>
        <h3 className="mb-1 line-clamp-2 min-h-[2.5rem] text-sm font-medium leading-5 text-slate-800 group-hover:text-brand-600 dark:text-slate-100 dark:group-hover:text-brand-400">
          {clampTitle(product.title, 70)}
        </h3>
        <PriceTag current={product.current_price} original={product.original_price} size="sm" />
        {product.max_price != null && product.max_price > 0 && (
          <div className="mt-0.5 text-[11px] text-slate-400 dark:text-slate-500">Max budget: {formatINR(product.max_price)}</div>
        )}

        {/* Actions */}
        <div className="mt-2.5 flex items-center gap-2">
          <BuyButton product={product} className="flex-1" label="Buy" />
          <button
            onClick={onRemove}
            title="Remove"
            className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg transition ${
              confirming
                ? 'bg-red-600 text-white'
                : 'text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-500/10'
            }`}
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
        {confirming && (
          <div className="mt-1.5 rounded bg-red-50 px-2 py-1 text-[11px] font-medium text-red-600 dark:bg-red-500/10 dark:text-red-400">
            Click ✕ again to confirm
          </div>
        )}
      </div>
    </article>
  );
}
