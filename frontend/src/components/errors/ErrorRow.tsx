import { RotateCcw, AlertTriangle } from 'lucide-react';
import { FailureRecord } from '../../lib/types';
import { formatDate, titleCase } from '../../lib/format';
import { PlatformBadge } from '../ui/PlatformBadge';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { useRetryError } from '../../hooks';
import { useToast } from '../../context/ToastContext';

export function ErrorRow({ e }: { e: FailureRecord }) {
  const toast = useToast();
  const retry = useRetryError();

  return (
    <div className="card p-4">
      <div className="flex flex-wrap items-start gap-3">
        <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-red-50 text-red-500 dark:bg-red-500/10">
          <AlertTriangle className="h-4 w-4" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-medium text-slate-800 dark:text-slate-100">{e.product_name ?? 'Unknown product'}</span>
            {e.platform && <PlatformBadge platform={e.platform} />}
            {e.retryable && <Badge tone="amber">retryable</Badge>}
          </div>
          <div className="mt-0.5 text-sm text-slate-500 dark:text-slate-400">{e.reason}{e.stage ? ` · stage: ${e.stage}` : ''}</div>
          {e.message && <div className="mt-1 text-xs text-slate-400">{e.message}</div>}
          <div className="mt-1.5 flex items-center gap-2 text-[11px] text-slate-400">
            <span>{e.id}</span>
            <span>·</span>
            <span>{formatDate(e.timestamp)}</span>
          </div>
        </div>
        <Button
          variant="outline"
          size="sm"
          className="shrink-0"
          disabled={!e.retryable}
          onClick={() => retry.mutate(e.id, { onSuccess: () => toast.success('Retry queued'), onError: () => toast.error('Retry failed') })}
          loading={retry.isPending}
        >
          <RotateCcw className="h-4 w-4" /> Retry
        </Button>
      </div>
    </div>
  );
}

export function ErrorSummaryCard({ summary }: { summary?: { summary: { total_attempts: number; successful: number; failed: number; success_rate: number; by_reason: Array<{ reason: string; count: number }>; retryable_count: number } } }) {
  if (!summary) return null;
  const s = summary.summary;
  return (
    <div className="card p-4">
      <div className="grid grid-cols-2 gap-3 text-center sm:grid-cols-5">
        {[
          { label: 'Attempts', value: s.total_attempts },
          { label: 'Success', value: s.successful },
          { label: 'Failed', value: s.failed },
          { label: 'Rate', value: `${Math.round(s.success_rate * 100)}%` },
          { label: 'Retryable', value: s.retryable_count },
        ].map((x) => (
          <div key={x.label} className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/60">
            <div className="text-2xl font-bold text-slate-900 dark:text-white">{x.value}</div>
            <div className="text-[11px] uppercase tracking-wide text-slate-400">{x.label}</div>
          </div>
        ))}
      </div>
      {s.by_reason.length > 0 && (
        <div className="mt-3 border-t border-slate-100 pt-3 dark:border-slate-800">
          <div className="mb-1.5 text-xs font-medium uppercase tracking-wide text-slate-400">By reason</div>
          <div className="flex flex-wrap gap-1.5">
            {s.by_reason.map((r) => (
              <Badge key={r.reason} tone="slate">{titleCase(r.reason)} · {r.count}</Badge>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
