import { useState } from 'react';
import { Bell, Zap, Trash2, Plus, PackageSearch, Timer } from 'lucide-react';
import { useAddWatchlist, useRemoveWatchlist, useUpdateWatchlist, useWatchlist } from '../hooks';
import { useToast } from '../context/ToastContext';
import { Platform } from '../lib/types';
import { formatINR, timeAgo } from '../lib/format';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Badge } from '../components/ui/Badge';
import { PlatformBadge } from '../components/ui/PlatformBadge';
import { EmptyState } from '../components/ui/EmptyState';
import { RowSkeleton } from '../components/ui/Skeleton';
import { Button } from '../components/ui/Button';

const PLATFORMS: Platform[] = ['flipkart', 'amazon', 'myntra', 'ajio'];

export function WatchlistPage() {
  const toast = useToast();
  const { data, isLoading, isError } = useWatchlist();
  const add = useAddWatchlist();
  const remove = useRemoveWatchlist();
  const update = useUpdateWatchlist();

  const [pid, setPid] = useState('');
  const [platform, setPlatform] = useState<Platform>('flipkart');
  const [expected, setExpected] = useState('');

  const onAdd = () => {
    if (!pid.trim()) return toast.warn('Enter a product ID');
    add.mutate(
      { product_id: pid.trim(), platform, expected_price: expected ? Number(expected) : undefined },
      {
        onSuccess: () => {
          toast.success('Added to restock watchlist');
          setPid('');
          setExpected('');
        },
        onError: () => toast.error('Add failed'),
      },
    );
  };

  if (isLoading) return <RowSkeleton rows={4} />;
  if (isError) return <p className="text-sm text-red-500">Failed to load watchlist.</p>;

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Restock watchlist"
        subtitle="The monitor polls these products and pings you (or auto-buys) when they come back in stock."
      />

      {/* Add form */}
      <div className="card flex flex-wrap items-end gap-3 p-4">
        <div className="min-w-[200px] flex-1">
          <label className="label">Product ID</label>
          <input value={pid} onChange={(e) => setPid(e.target.value)} placeholder="e.g. MB-D2309-456" className="input" />
        </div>
        <div>
          <label className="label">Platform</label>
          <select value={platform} onChange={(e) => setPlatform(e.target.value as Platform)} className="input w-auto">
            {PLATFORMS.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="label">Expected price (₹)</label>
          <input value={expected} onChange={(e) => setExpected(e.target.value.replace(/[^\d]/g, ''))} placeholder="Optional" className="input w-36" />
        </div>
        <Button onClick={onAdd} loading={add.isPending}>
          <Plus className="h-4 w-4" /> Add
        </Button>
      </div>

      {!data || data.watchlist.length === 0 ? (
        <EmptyState icon={<PackageSearch className="h-7 w-7" />} title="Nothing being watched" subtitle="Add out-of-stock products above — you'll be alerted the moment they return." />
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          {data.watchlist.map((w) => (
            <div key={w.product_id} className="card p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5">
                    <PlatformBadge platform={w.platform} />
                    <Badge tone={w.status === 'available' ? 'green' : 'amber'}>{w.status ?? 'watching'}</Badge>
                  </div>
                  <h3 className="mt-1.5 truncate text-sm font-semibold text-slate-900 dark:text-white">{w.title ?? w.product_id}</h3>
                  <div className="mt-0.5 text-xs text-slate-400">{w.product_id}{w.size_variant ? ` · ${w.size_variant}` : ''}</div>
                </div>
                <button
                  onClick={() => remove.mutate(w.product_id, { onSuccess: () => toast.success('Removed') })}
                  className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-500/10"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div className="mt-2 flex items-center gap-4 text-sm text-slate-500 dark:text-slate-400">
                {w.expected_price != null && (
                  <span className="inline-flex items-center gap-1"><Timer className="h-3.5 w-3.5" /> buy under {formatINR(w.expected_price)}</span>
                )}
                {w.last_checked && <span className="text-xs">checked {timeAgo(w.last_checked)}</span>}
              </div>

              <div className="mt-3 flex gap-2">
                <button
                  onClick={() => update.mutate({ id: w.product_id, notify: !w.notify })}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    w.notify
                      ? 'bg-brand-50 text-brand-700 ring-1 ring-brand-200 dark:bg-brand-500/10 dark:text-brand-400'
                      : 'bg-slate-100 text-slate-500 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-400'
                  }`}
                >
                  <Bell className="h-3.5 w-3.5" /> {w.notify ? 'Notify on' : 'Notify off'}
                </button>
                <button
                  onClick={() => update.mutate({ id: w.product_id, auto_buy_on_restock: !w.auto_buy_on_restock })}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    w.auto_buy_on_restock
                      ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-500/10 dark:text-emerald-400'
                      : 'bg-slate-100 text-slate-500 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-400'
                  }`}
                >
                  <Zap className="h-3.5 w-3.5" /> {w.auto_buy_on_restock ? 'Auto-buy on' : 'Auto-buy off'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
