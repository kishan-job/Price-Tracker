import { Product } from '../../lib/types';

/** Shimmer placeholder while product data loads — mirrors ProductCard layout. */
export function ProductSkeleton() {
  return (
    <div className="card animate-pulse overflow-hidden">
      <div className="aspect-square w-full bg-slate-200 dark:bg-slate-800" />
      <div className="space-y-2 p-4">
        <div className="h-3 w-16 rounded bg-slate-200 dark:bg-slate-800" />
        <div className="h-4 w-full rounded bg-slate-200 dark:bg-slate-800" />
        <div className="h-4 w-2/3 rounded bg-slate-200 dark:bg-slate-800" />
        <div className="h-6 w-24 rounded bg-slate-200 dark:bg-slate-800" />
        <div className="flex gap-2 pt-1">
          <div className="h-8 flex-1 rounded bg-slate-200 dark:bg-slate-800" />
          <div className="h-8 w-8 rounded bg-slate-200 dark:bg-slate-800" />
        </div>
      </div>
    </div>
  );
}

export function ProductGridSkeleton({ count = 8 }: { count?: number }) {
  return (
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
      {Array.from({ length: count }).map((_, i) => (
        <ProductSkeleton key={i} />
      ))}
    </div>
  );
}

export function RowSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="card animate-pulse flex items-center gap-4 p-4">
          <div className="h-14 w-14 shrink-0 rounded bg-slate-200 dark:bg-slate-800" />
          <div className="flex-1 space-y-2">
            <div className="h-4 w-1/2 rounded bg-slate-200 dark:bg-slate-800" />
            <div className="h-3 w-1/3 rounded bg-slate-200 dark:bg-slate-800" />
          </div>
          <div className="h-6 w-20 rounded bg-slate-200 dark:bg-slate-800" />
        </div>
      ))}
    </div>
  );
}

export function productToSkeletonKey(p: Product): string {
  return p.id + p.platform;
}
