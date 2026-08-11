import { UserCheck, Ban, ShieldAlert } from 'lucide-react';
import { Account } from '../../lib/types';
import { Badge } from '../ui/Badge';

export function AccountCard({ a }: { a: Account }) {
  const health = a.blocked ? 'Blocked' : a.shadow_banned ? 'Shadow-banned' : a.enabled ? 'Active' : 'Disabled';
  const tone = a.blocked || a.shadow_banned || !a.enabled ? ('red' as const) : a.cod_remaining > 0 ? ('green' as const) : ('amber' as const);

  return (
    <div className="card p-4">
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-2">
          <span className="flex h-9 w-9 items-center justify-center rounded-full bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
            <UserCheck className="h-5 w-5" />
          </span>
          <div>
            <div className="font-semibold text-slate-900 dark:text-white">{a.label}</div>
            <div className="text-xs text-slate-400">{a.id}</div>
          </div>
        </div>
        <Badge tone={tone}>{health}</Badge>
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2 text-sm">
        <div className="rounded-lg bg-slate-50 p-2 dark:bg-slate-800/60">
          <div className="text-[11px] text-slate-400">COD used (window)</div>
          <div className="font-semibold text-slate-800 dark:text-slate-100">{a.cod_used_in_window}/{a.max_consecutive}</div>
        </div>
        <div className="rounded-lg bg-slate-50 p-2 dark:bg-slate-800/60">
          <div className="text-[11px] text-slate-400">COD remaining</div>
          <div className="font-semibold text-emerald-600 dark:text-emerald-400">{a.cod_remaining}</div>
        </div>
      </div>

      <div className="mt-2 flex gap-1.5 text-[11px] text-slate-400">
        {a.blocked && (
          <span className="inline-flex items-center gap-1"><Ban className="h-3 w-3" /> blocked by guard</span>
        )}
        {a.shadow_banned && (
          <span className="inline-flex items-center gap-1"><ShieldAlert className="h-3 w-3" /> shadow-banned</span>
        )}
      </div>
    </div>
  );
}
