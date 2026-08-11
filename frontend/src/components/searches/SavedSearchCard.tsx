import { Play, Trash2, Bell, BellOff, Clock } from 'lucide-react';
import { useDeleteSearch, useRunSearch } from '../../hooks';
import { useToast } from '../../context/ToastContext';
import { SavedSearch } from '../../lib/types';
import { formatINR, timeAgo, titleCase } from '../../lib/format';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';

export function SavedSearchCard({ s }: { s: SavedSearch }) {
  const toast = useToast();
  const run = useRunSearch();
  const del = useDeleteSearch();

  const onRun = () =>
    run.mutate(s.id, {
      onSuccess: (res) => toast.success(`Search ran · ${res.new_matches} new match${res.new_matches === 1 ? '' : 'es'} out of ${res.count}`),
      onError: () => toast.error('Run failed'),
    });

  return (
    <div className="card p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="truncate font-semibold text-slate-900 dark:text-white">{s.name}</h3>
          <p className="mt-0.5 truncate text-sm text-slate-500 dark:text-slate-400">{s.query}</p>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <button
            onClick={() => toast.info('Toggle notify on the search edit')}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            title={s.notify ? 'Notifications on' : 'Notifications off'}
          >
            {s.notify ? <Bell className="h-4 w-4 text-brand-500" /> : <BellOff className="h-4 w-4" />}
          </button>
          <button onClick={onRun} disabled={run.isPending} title="Run now" className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800">
            <Play className="h-4 w-4" />
          </button>
          <button
            onClick={() => del.mutate(s.id, { onSuccess: () => toast.success('Search deleted') })}
            title="Delete"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-500/10"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center gap-1.5 text-xs">
        {s.platform && s.platform !== 'all' && <Badge tone="blue">{titleCase(s.platform)}</Badge>}
        {s.max_price != null && <Badge tone="slate">max {formatINR(s.max_price)}</Badge>}
        {s.min_discount_percent != null && <Badge tone="green">≥{s.min_discount_percent}% off</Badge>}
        {s.last_match_count != null && <Badge tone="amber">{s.last_match_count} matches</Badge>}
        {s.last_run_at && (
          <span className="inline-flex items-center gap-1 text-slate-400">
            <Clock className="h-3 w-3" /> {timeAgo(s.last_run_at)}
          </span>
        )}
      </div>

      <div className="mt-3">
        <Button variant="outline" size="sm" onClick={onRun} loading={run.isPending} className="w-full">
          <Play className="h-4 w-4" /> Run now
        </Button>
      </div>
    </div>
  );
}
