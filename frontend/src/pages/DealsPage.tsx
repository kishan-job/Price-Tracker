import { Zap } from 'lucide-react';
import { useDeals } from '../hooks';
import { DealsGrid } from '../components/deals/DealsGrid';
import { SectionHeader } from '../components/ui/SectionHeader';
import { EmptyState } from '../components/ui/EmptyState';

export function DealsPage() {
  const { data, isLoading, isError } = useDeals();

  return (
    <div className="space-y-5">
      <SectionHeader title="⚡ Lightning deals" subtitle="Time-limited offers across platforms — grab them before the window closes." />

      {isLoading && <p className="py-8 text-center text-sm text-slate-400">Loading deals…</p>}
      {isError && <p className="py-8 text-center text-sm text-red-500">Failed to load deals.</p>}
      {data && data.length === 0 && (
        <EmptyState icon={<Zap className="h-7 w-7" />} title="No active lightning deals" subtitle="Check back soon — deals refresh continuously." />
      )}
      {data && data.length > 0 && <DealsGrid deals={data} />}
    </div>
  );
}
