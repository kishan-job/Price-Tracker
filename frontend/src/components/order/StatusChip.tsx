import { Badge } from '../ui/Badge';

const map: Record<string, { tone: 'green' | 'red' | 'amber' | 'blue' | 'slate'; label: string }> = {
  PLACED: { tone: 'green', label: 'Placed' },
  CANCELLED: { tone: 'red', label: 'Cancelled' },
  FAILED: { tone: 'red', label: 'Failed' },
  PENDING: { tone: 'amber', label: 'Pending' },
  PENDING_APPROVAL: { tone: 'amber', label: 'Awaiting approval' },
};

export function StatusChip({ status }: { status?: string }) {
  const s = map[status ?? ''] ?? { tone: 'slate' as const, label: status ?? 'Unknown' };
  return <Badge tone={s.tone}>{s.label}</Badge>;
}
