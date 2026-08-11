import { useState } from 'react';
import { ShoppingBag } from 'lucide-react';
import { Product } from '../../lib/types';

/** Product thumbnail with a branded gradient placeholder when no image is set. */
export function ProductImage({ product, className = '' }: { product: Product; className?: string }) {
  const [err, setErr] = useState(false);
  const src = product.image_url;

  if (src && !err) {
    return (
      <img
        src={src}
        alt={product.title}
        loading="lazy"
        onError={() => setErr(true)}
        className={`object-cover ${className}`}
      />
    );
  }

  const grad: Record<string, string> = {
    flipkart: 'from-blue-500/20 to-blue-600/10',
    amazon: 'from-amber-500/20 to-amber-600/10',
    myntra: 'from-pink-500/20 to-pink-600/10',
    ajio: 'from-violet-500/20 to-violet-600/10',
  };
  const icon = grad[product.platform] ?? 'from-slate-500/20 to-slate-600/10';

  return (
    <div className={`flex items-center justify-center bg-gradient-to-br ${icon} ${className}`}>
      <ShoppingBag className="h-10 w-10 text-slate-400/70" />
    </div>
  );
}
