import { useGroups } from '../hooks';
import { GroupPanel } from '../components/groups/GroupPanel';
import { SectionHeader } from '../components/ui/SectionHeader';

export function GroupsPage() {
  const { data, isLoading, isError } = useGroups();

  return (
    <div className="space-y-5">
      <SectionHeader title="Grouped purchases" subtitle="Bundle deals (Buy 2 Get 1, category combos, multi-packs) auto-detected and grouped for max savings." />

      {isLoading && <p className="py-8 text-center text-sm text-slate-400">Loading group status…</p>}
      {isError && <p className="py-8 text-center text-sm text-red-500">Failed to load group status.</p>}
      {data && <GroupPanel data={data} />}
    </div>
  );
}
