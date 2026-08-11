import { useSearchParams } from 'react-router-dom';
import { Bookmark, Layers, Package, SearchX } from 'lucide-react';
import { useCatalog, useProducts, useSaveSearch } from '../hooks';
import { useToast } from '../context/ToastContext';
import { Product } from '../lib/types';
import { SearchBar } from '../components/product/SearchBar';
import { ProductGrid } from '../components/product/ProductGrid';
import { ProductGridSkeleton } from '../components/ui/Skeleton';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { SectionHeader } from '../components/ui/SectionHeader';

export function StorePage() {
  const [params, setParams] = useSearchParams();
  const q = params.get('q') ?? '';
  const mode = params.get('mode') ?? (q ? 'search' : 'tracked');
  const toast = useToast();
  const save = useSaveSearch();

  const tracked = useProducts();
  const search = useCatalog(q ? { query: q } : { query: '' });
  const browse = useCatalog({ query: '' });

  let products: Product[] | undefined;
  let loading = false;
  let error = false;
  let title: string;
  let subtitle: string;

  if (mode === 'catalog') {
    products = browse.data?.results;
    loading = browse.isLoading;
    error = browse.isError;
    title = 'Browse all platforms';
    subtitle = 'Every product across the enabled stores — filter & sort to find your deal.';
  } else if (mode === 'search' && q) {
    products = search.data?.results;
    loading = search.isLoading;
    error = search.isError;
    title = `Results for “${q}”`;
    subtitle = `${search.data?.count ?? 0} products matched — filter, sort, and buy from any platform.`;
  } else {
    products = tracked.data?.products;
    loading = tracked.isLoading;
    error = tracked.isError;
    title = 'Tracked products';
    subtitle = 'Products the monitor is following, with your budget (max price) and discount goals.';
  }

  const onSaveSearch = () => {
    save.mutate(
      { name: q, query: q },
      { onSuccess: () => toast.success('Search saved — we’ll alert you on new matches'), onError: () => toast.error('Save failed') },
    );
  };

  return (
    <div className="space-y-5">
      <SectionHeader title={title} subtitle={subtitle} />

      {/* Hero search */}
      <SearchBar autoFocus={mode === 'search' && !q} />

      {/* Mode pills */}
      <div className="flex flex-wrap items-center gap-2">
        {[
          { key: 'tracked', label: 'Tracked', icon: Package },
          { key: 'catalog', label: 'Browse catalog', icon: Layers },
        ].map((m) => (
          <button
            key={m.key}
            onClick={() => setParams(m.key === 'tracked' ? {} : { mode: 'catalog' })}
            className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm font-medium transition ${
              mode === m.key
                ? 'bg-brand-600 text-white shadow-sm'
                : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700'
            }`}
          >
            <m.icon className="h-4 w-4" /> {m.label}
          </button>
        ))}
        {mode === 'search' && q && (
          <Button variant="outline" size="sm" onClick={onSaveSearch} loading={save.isPending}>
            <Bookmark className="h-4 w-4" /> Save this search
          </Button>
        )}
        {q && (
          <Badge tone="blue" className="ml-auto">
            {search.data?.count ?? 0} results
          </Badge>
        )}
      </div>

      {/* Results */}
      {loading ? (
        <ProductGridSkeleton count={10} />
      ) : error ? (
        <div className="card p-6 text-center text-sm text-red-500">Failed to load products — is the backend on :8001?</div>
      ) : products && products.length > 0 ? (
        <ProductGrid products={products} loading={false} error={false} refetch={undefined} title={title} />
      ) : (
        <div className="card p-6 text-center">
          <SearchX className="mx-auto mb-2 h-10 w-10 text-slate-300" />
          <p className="text-sm text-slate-500">
            {mode === 'search' ? 'No results found for this search.' : 'No products yet. Try browsing the catalog or searching for something.'}
          </p>
        </div>
      )}
    </div>
  );
}
