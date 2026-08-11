import { ReactNode } from 'react';

export function StatCard({
  label,
  value,
  sub,
  icon,
  accent = 'brand',
}: {
  label: string;
  value: ReactNode;
  sub?: ReactNode;
  icon?: ReactNode;
  accent?: 'brand' | 'green' | 'red' | 'amber' | 'blue';
}) {
  const accents: Record<string, string> = {
    brand: 'bg-brand-100 text-brand-700 dark:bg-brand-500/20 dark:text-brand-400',
    green: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-400',
    red: 'bg-red-100 text-red-700 dark:bg-red-500/20 dark:text-red-400',
    amber: 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-400',
    blue: 'bg-sky-100 text-sky-700 dark:bg-sky-500/20 dark:text-sky-400',
  };
  return (
    <div className="card flex items-start gap-3 p-4">
      {icon && <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${accents[accent]}`}>{icon}</div>}
      <div className="min-w-0">
        <div className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">{label}</div>
        <div className="mt-0.5 truncate text-2xl font-bold text-slate-900 dark:text-white">{value}</div>
        {sub && <div className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">{sub}</div>}
      </div>
    </div>
  );
}
