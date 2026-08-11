import { Trash2, AlertTriangle } from 'lucide-react';
import { useClearErrors, useErrors, useErrorSummary } from '../hooks';
import { useToast } from '../context/ToastContext';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Button } from '../components/ui/Button';
import { ErrorRow, ErrorSummaryCard } from '../components/errors/ErrorRow';
import { EmptyState } from '../components/ui/EmptyState';
import { RowSkeleton } from '../components/ui/Skeleton';

export function ErrorsPage() {
  const toast = useToast();
  const { data, isLoading, isError } = useErrors();
  const { data: summary } = useErrorSummary();
  const clear = useClearErrors();

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Failed purchases"
        subtitle="Every failed checkout with the reason — retry retryable failures or adjust settings."
        action={
          data && data.count > 0 ? (
            <Button variant="outline" size="sm" className="text-red-600 dark:text-red-400" onClick={() => clear.mutate(undefined, { onSuccess: () => toast.success('Error log cleared') })}>
              <Trash2 className="h-4 w-4" /> Clear log
            </Button>
          ) : undefined
        }
      />

      <ErrorSummaryCard summary={summary} />

      {isLoading && <RowSkeleton rows={4} />}
      {isError && <p className="text-sm text-red-500">Failed to load errors.</p>}
      {data && data.errors.length === 0 && (
        <EmptyState icon={<AlertTriangle className="h-7 w-7" />} title="No failures 🎉" subtitle="Every checkout has succeeded — nothing to fix." />
      )}
      {data && data.errors.length > 0 && (
        <div className="space-y-3">
          {data.errors.map((e) => (
            <ErrorRow key={e.id} e={e} />
          ))}
        </div>
      )}
    </div>
  );
}
