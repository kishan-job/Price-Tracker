import { Platform } from '../../lib/types';
import { titleCase } from '../../lib/format';

const styles: Record<string, string> = {
  flipkart: 'bg-blue-100 text-blue-800 dark:bg-blue-500/20 dark:text-blue-300',
  amazon: 'bg-amber-100 text-amber-800 dark:bg-amber-500/20 dark:text-amber-300',
  myntra: 'bg-pink-100 text-pink-800 dark:bg-pink-500/20 dark:text-pink-300',
  ajio: 'bg-violet-100 text-violet-800 dark:bg-violet-500/20 dark:text-violet-300',
};

export function PlatformBadge({ platform, className = '' }: { platform: Platform | string; className?: string }) {
  const s = platform as string;
  return (
    <span className={`inline-flex items-center rounded px-1.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${styles[s] ?? 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'} ${className}`}>
      {titleCase(s)}
    </span>
  );
}
