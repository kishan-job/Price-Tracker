import { useState } from 'react';
import { BellPlus, Search } from 'lucide-react';
import { useSaveSearch, useSearches } from '../hooks';
import { useToast } from '../context/ToastContext';
import { Platform } from '../lib/types';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Button } from '../components/ui/Button';
import { SavedSearchCard } from '../components/searches/SavedSearchCard';
import { EmptyState } from '../components/ui/EmptyState';

const PLATFORMS: Array<Platform | 'all'> = ['all', 'flipkart', 'amazon', 'myntra', 'ajio'];

export function SavedSearchesPage() {
  const toast = useToast();
  const { data, isLoading } = useSearches();
  const save = useSaveSearch();

  const [name, setName] = useState('');
  const [query, setQuery] = useState('');
  const [platform, setPlatform] = useState<Platform | 'all'>('all');
  const [maxPrice, setMaxPrice] = useState('');
  const [minDiscount, setMinDiscount] = useState('');

  const onSave = () => {
    if (!name.trim() || !query.trim()) return toast.warn('Enter both a name and a search query');
    save.mutate(
      {
        name: name.trim(),
        query: query.trim(),
        platform: platform === 'all' ? null : platform,
        max_price: maxPrice ? Number(maxPrice) : null,
        min_discount_percent: minDiscount ? Number(minDiscount) : null,
        notify: true,
      },
      {
        onSuccess: () => {
          toast.success('Search saved — we’ll run it on a schedule and alert you');
          setName('');
          setQuery('');
          setMaxPrice('');
          setMinDiscount('');
        },
        onError: () => toast.error('Save failed'),
      },
    );
  };

  return (
    <div className="space-y-5">
      <SectionHeader title="Saved searches" subtitle="Re-run your favourite searches on a schedule — get alerted the moment something new matches." />

      {/* Create form */}
      <div className="card grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-5">
        <div>
          <label className="label">Name</label>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Cheap sneakers" className="input" />
        </div>
        <div>
          <label className="label">Search query</label>
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="e.g. running shoes" className="input" />
        </div>
        <div>
          <label className="label">Platform</label>
          <select value={platform} onChange={(e) => setPlatform(e.target.value as Platform | 'all')} className="input">
            {PLATFORMS.map((p) => (
              <option key={p} value={p}>{p === 'all' ? 'All platforms' : p}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="label">Max price (₹)</label>
          <input value={maxPrice} onChange={(e) => setMaxPrice(e.target.value.replace(/[^\d]/g, ''))} placeholder="Any" className="input" />
        </div>
        <div>
          <label className="label">Min discount (%)</label>
          <input value={minDiscount} onChange={(e) => setMinDiscount(e.target.value.replace(/[^\d]/g, ''))} placeholder="Any" className="input" />
        </div>
        <div className="sm:col-span-2 lg:col-span-5">
          <Button onClick={onSave} loading={save.isPending}>
            <BellPlus className="h-4 w-4" /> Save search
          </Button>
        </div>
      </div>

      {isLoading ? (
        <p className="py-8 text-center text-sm text-slate-400">Loading saved searches…</p>
      ) : !data || data.searches.length === 0 ? (
        <EmptyState icon={<Search className="h-7 w-7" />} title="No saved searches" subtitle="Save a search above and the monitor will re-run it for you." />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.searches.map((s) => (
            <SavedSearchCard key={s.id} s={s} />
          ))}
        </div>
      )}
    </div>
  );
}
