import { ClipboardList, CheckCircle2, XCircle, AlertCircle, Wallet, PiggyBank } from 'lucide-react';
import { OrderSummary } from '../../lib/types';
import { formatINR } from '../../lib/format';
import { StatCard } from '../ui/StatCard';

export function OrderSummaryBar({ summary }: { summary?: OrderSummary }) {
  if (!summary) return null;
  return (
    <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
      <StatCard label="Total orders" value={summary.total_orders} icon={<ClipboardList className="h-5 w-5" />} accent="blue" />
      <StatCard label="Placed" value={summary.placed} icon={<CheckCircle2 className="h-5 w-5" />} accent="green" />
      <StatCard label="Cancelled" value={summary.cancelled} icon={<XCircle className="h-5 w-5" />} accent="red" />
      <StatCard label="Failed" value={summary.failed} icon={<AlertCircle className="h-5 w-5" />} accent="amber" />
      <StatCard label="Total spent" value={formatINR(summary.total_spent)} icon={<Wallet className="h-5 w-5" />} accent="brand" />
      <StatCard label="Total saved" value={formatINR(summary.total_saved)} sub={`avg ${summary.average_discount}% off`} icon={<PiggyBank className="h-5 w-5" />} accent="green" />
    </div>
  );
}
