import { Users, Check, X, Clock, PackagePlus } from 'lucide-react';
import { GroupStatus } from '../../lib/types';
import { formatINR, formatCountdown } from '../../lib/format';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { EmptyState } from '../ui/EmptyState';
import { useApproveGroup } from '../../hooks';
import { useToast } from '../../context/ToastContext';

function remainingSeconds(expiresAt: string): number {
  const t = new Date(expiresAt).getTime();
  if (Number.isNaN(t)) return 0;
  return Math.max(0, Math.floor((t - Date.now()) / 1000));
}

export function GroupPanel({ data }: { data?: GroupStatus }) {
  const toast = useToast();
  const approve = useApproveGroup();

  if (!data) return null;

  const decide = (groupId: string, approved: boolean) =>
    approve.mutate(
      { group_id: groupId, approved },
      { onSuccess: () => toast.success(approved ? 'Group approved — checkout started' : 'Group declined'), onError: () => toast.error('Action failed') },
    );

  return (
    <div className="space-y-4">
      {/* Pool */}
      <div className="card p-4">
        <div className="mb-2 flex items-center gap-2 text-sm font-semibold">
          <PackagePlus className="h-4 w-4 text-brand-600" /> Bundle pool
          <Badge tone="slate">{data.pool.items.length}/{data.pool.target_count}</Badge>
          <Badge tone="green">value {formatINR(data.pool.total_value)}</Badge>
          <Badge tone={data.enabled ? 'green' : 'slate'}>{data.mode}</Badge>
        </div>
        {data.pool.items.length === 0 ? (
          <p className="text-sm text-slate-400">No items in the pool yet — add products from a matching list or the store.</p>
        ) : (
          <ul className="mt-1 divide-y divide-slate-100 dark:divide-slate-800">
            {data.pool.items.map((it) => (
              <li key={`${it.platform}:${it.id}`} className="flex items-center gap-2 py-1.5 text-sm">
                <span className="min-w-0 flex-1 truncate">{it.title}</span>
                <span className="text-slate-400">{it.platform}</span>
                <span className="font-semibold">{formatINR(it.current_price)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* Matching items */}
      {data.matching_items.length > 0 && (
        <div className="card p-4">
          <div className="mb-2 text-sm font-semibold">Matching items (add to pool)</div>
          <ul className="divide-y divide-slate-100 dark:divide-slate-800">
            {data.matching_items.map((it) => (
              <li key={`${it.platform}:${it.id}`} className="flex items-center gap-2 py-2 text-sm">
                <span className="min-w-0 flex-1 truncate">{it.title}</span>
                <span className="font-semibold">{formatINR(it.current_price)}</span>
                <span className="text-xs text-slate-400">{it.platform}</span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* Pending groups */}
      {data.pending_groups.length === 0 ? (
        <EmptyState icon={<Users className="h-7 w-7" />} title="No pending group approvals" subtitle="When the monitor finds a bundle deal, it'll show up here for your review." />
      ) : (
        data.pending_groups.map((g) => {
          const secs = remainingSeconds(g.expires_at);
          return (
            <div key={g.group_id} className="card p-4">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="font-semibold">{g.title}</h3>
                <Badge tone="brand">Save {Math.round(g.savings_percent)}%</Badge>
                <span className={`ml-auto inline-flex items-center gap-1 text-xs font-medium ${secs > 0 ? 'text-amber-600' : 'text-red-500'}`}>
                  <Clock className="h-3.5 w-3.5" /> {formatCountdown(secs)}
                </span>
              </div>
              <div className="mt-2 flex flex-wrap items-center gap-2 text-sm">
                <span className="text-slate-400">Subtotal</span>
                <span className="line-through text-slate-400">{formatINR(g.subtotal)}</span>
                <span className="font-bold">{formatINR(g.final_total)}</span>
              </div>
              <ul className="mt-2 space-y-1 text-sm text-slate-500">
                {g.items.map((it) => (
                  <li key={`${it.platform}:${it.id}`} className="truncate">• {it.title}</li>
                ))}
              </ul>
              <div className="mt-3 flex gap-2">
                <Button variant="success" size="sm" onClick={() => decide(g.group_id, true)} loading={approve.isPending}>
                  <Check className="h-4 w-4" /> Approve
                </Button>
                <Button variant="outline" size="sm" onClick={() => decide(g.group_id, false)} className="text-red-600 dark:text-red-400">
                  <X className="h-4 w-4" /> Decline
                </Button>
              </div>
            </div>
          );
        })
      )}
    </div>
  );
}
