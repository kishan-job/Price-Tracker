import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, ExternalLink, GitCompareArrows, Ruler, PackageSearch } from 'lucide-react';
import { useProductDetail } from '../hooks';
import { discountOf, formatINR, formatDate, titleCase } from '../lib/format';
import { ProductImage } from '../components/product/ProductImage';
import { PlatformBadge } from '../components/ui/PlatformBadge';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { BuyButton } from '../components/product/BuyButton';
import { WishlistButton } from '../components/product/WishlistButton';
import { PriceHistoryChart } from '../components/charts/PriceHistoryChart';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Spinner } from '../components/ui/Spinner';

export function ProductDetailPage() {
  const { platform = '', id = '' } = useParams();
  const navigate = useNavigate();
  const { data, isLoading, isError } = useProductDetail(platform, id);

  if (isLoading) return <Spinner label="Loading product…" />;
  if (isError || !data?.product) {
    return (
      <div className="card p-8 text-center text-sm text-slate-500">
        Could not load this product. It may have been removed from the platform catalog.
        <div className="mt-4"><Button variant="outline" size="sm" onClick={() => navigate(-1)}>Go back</Button></div>
      </div>
    );
  }

  const p = data.product;
  const d = discountOf(p);

  return (
    <div className="space-y-5">
      <button onClick={() => navigate(-1)} className="link inline-flex items-center gap-1 text-sm">
        <ArrowLeft className="h-4 w-4" /> Back
      </button>

      <div className="card overflow-hidden">
        <div className="grid gap-6 p-5 md:grid-cols-[300px_1fr]">
          {/* Image */}
          <div className="relative mx-auto w-full max-w-[300px]">
            <div className="aspect-square overflow-hidden rounded-xl bg-slate-100 dark:bg-slate-800">
              <ProductImage product={p} className="h-full w-full" />
            </div>
            <div className="absolute left-2 top-2"><PlatformBadge platform={p.platform} /></div>
            {d > 0 && <Badge tone="brand" className="absolute bottom-2 left-2 bg-brand-600 text-white ring-0">{d}% OFF</Badge>}
          </div>

          {/* Info */}
          <div className="min-w-0">
            <div className="mb-1 flex items-center gap-2 text-xs text-slate-400">
              {p.brand && <span className="font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">{p.brand}</span>}
              {p.category && <span>· {p.category}</span>}
            </div>
            <h1 className="text-xl font-bold leading-snug text-slate-900 dark:text-white sm:text-2xl">{p.title}</h1>

            <div className="mt-3 flex flex-wrap items-baseline gap-3">
              <span className="text-3xl font-bold text-slate-900 dark:text-white">{formatINR(p.current_price)}</span>
              {p.original_price != null && p.original_price > 0 && (
                <span className="text-lg text-slate-400 line-through">{formatINR(p.original_price)}</span>
              )}
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-2 text-sm text-slate-500 dark:text-slate-400">
              {p.size_variant && (
                <span className="inline-flex items-center gap-1"><Ruler className="h-4 w-4" /> Size {p.size_variant}</span>
              )}
              <Badge tone={p.in_stock === false ? 'red' : 'green'}>{p.in_stock === false ? 'Out of stock' : 'In stock'}</Badge>
              {p.lightning_deal && <Badge tone="red">⚡ Lightning deal</Badge>}
              {p.max_price != null && <Badge tone="slate">max budget {formatINR(p.max_price)}</Badge>}
            </div>

            <div className="mt-5 flex flex-wrap items-center gap-2.5">
              <BuyButton product={p} label="Buy now" size="lg" />
              <WishlistButton product={p} className="!h-10 !w-10" />
              <Button variant="outline" onClick={() => navigate(`/compare?q=${encodeURIComponent(p.title)}`)}>
                <GitCompareArrows className="h-4 w-4" /> Compare price
              </Button>
              {p.url && (
                <a href={p.url} target="_blank" rel="noreferrer" className="link inline-flex items-center gap-1 text-sm">
                  View on {titleCase(p.platform)} <ExternalLink className="h-3.5 w-3.5" />
                </a>
              )}
            </div>

            {p.added_at && <div className="mt-3 text-xs text-slate-400">Tracked since {formatDate(p.added_at)}</div>}
          </div>
        </div>

        {/* Price history */}
        <div className="border-t border-slate-100 p-5 dark:border-slate-800">
          <SectionHeader title="Price history" subtitle="Last 30 days" />
          <PriceHistoryChart history={data.history} maxPrice={p.max_price} />
        </div>
      </div>

      {/* Compare CTA */}
      <div className="card flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex items-center gap-3">
          <PackageSearch className="h-6 w-6 text-brand-600" />
          <div>
            <div className="text-sm font-semibold">Find a better price?</div>
            <div className="text-xs text-slate-400">Compare this product across Flipkart, Amazon, Myntra & AJIO.</div>
          </div>
        </div>
        <Button variant="outline" size="sm" onClick={() => navigate(`/compare?q=${encodeURIComponent(p.title)}`)}>
          <GitCompareArrows className="h-4 w-4" /> Compare now
        </Button>
      </div>
    </div>
  );
}
