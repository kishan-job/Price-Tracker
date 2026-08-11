import { ShieldAlert } from 'lucide-react';
import { useAccounts } from '../hooks';
import { AccountCard } from '../components/accounts/AccountCard';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Badge } from '../components/ui/Badge';

export function AccountsPage() {
  const { data, isLoading, isError } = useAccounts();

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Accounts & COD velocity"
        subtitle="Per-account Cash-on-Delivery limits guard against delivery-scan flags — prepaid fallback kicks in automatically."
      />

      {data?.cod_velocity && (
        <div className="card flex flex-wrap items-center gap-x-6 gap-y-2 p-4 text-sm">
          <span className="font-semibold">COD velocity guard</span>
          <Badge tone={data.cod_velocity.enabled ? 'green' : 'slate'}>{data.cod_velocity.enabled ? 'Enabled' : 'Disabled'}</Badge>
          <span className="text-slate-500">max {data.cod_velocity.max_consecutive} COD per {data.cod_velocity.window_minutes} min</span>
          <span className="text-slate-500">shadow-ban cooldown {data.cod_velocity.shadow_ban_cooldown_minutes} min</span>
          <span className="text-slate-500">prepaid fallback: {data.cod_velocity.prepaid_fallback ? 'on' : 'off'}</span>
        </div>
      )}

      {isLoading && <p className="py-8 text-center text-sm text-slate-400">Loading accounts…</p>}
      {isError && <p className="py-8 text-center text-sm text-red-500">Failed to load accounts.</p>}

      {data && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.accounts.map((a) => (
            <AccountCard key={a.id} a={a} />
          ))}
        </div>
      )}

      {data && data.accounts.length === 0 && (
        <div className="card flex items-center gap-3 p-6 text-sm text-slate-500">
          <ShieldAlert className="h-6 w-6 text-amber-500" />
          No accounts configured — add accounts in config.json under <code className="rounded bg-slate-100 px-1 py-0.5 dark:bg-slate-800">accounts</code>.
        </div>
      )}
    </div>
  );
}
