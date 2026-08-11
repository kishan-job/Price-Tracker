import { useState } from 'react';
import { Save, Settings2 } from 'lucide-react';
import { useConfig, useSaveConfig } from '../hooks';
import { useToast } from '../context/ToastContext';
import { AppConfig, PipelineMode } from '../lib/types';
import { formatINR } from '../lib/format';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Spinner } from '../components/ui/Spinner';

const MODES: Array<{ value: PipelineMode; label: string; desc: string }> = [
  { value: 'AUTO_BUY', label: 'Auto-buy', desc: 'Monitor purchases matching products automatically (within limits).' },
  { value: 'MANUAL_APPROVE', label: 'Manual approve', desc: 'Every buy needs your one-tap approval — safest mode.' },
  { value: 'LIST_ONLY', label: 'List only', desc: 'Monitor and alert only — never buy.' },
];

export function SettingsPage() {
  const toast = useToast();
  const { data: cfg, isLoading } = useConfig();
  const save = useSaveConfig();
  const [mode, setMode] = useState<PipelineMode | null>(null);
  const [maxPrice, setMaxPrice] = useState('');
  const [minDiscount, setMinDiscount] = useState('');

  if (isLoading || !cfg) return <Spinner label="Loading settings…" />;

  const pipeline = cfg.pipeline ?? ({} as NonNullable<AppConfig['pipeline']>);
  const tracking = cfg.tracking ?? ({} as NonNullable<AppConfig['tracking']>);
  const curMode = mode ?? pipeline.mode ?? 'MANUAL_APPROVE';
  const effectiveMax = maxPrice !== '' ? Number(maxPrice) : tracking.price_thresholds?.max_price;
  const effectiveMin = minDiscount !== '' ? Number(minDiscount) : tracking.price_thresholds?.min_discount_percent;

  const onSave = () => {
    // PUT /config/full REPLACES the whole config.json — merge the current
    // config so saving one setting never drops the rest (port, accounts,
    // payment, platforms…).
    save.mutate(
      {
        ...cfg,
        pipeline: { ...cfg.pipeline, mode: curMode },
        tracking: {
          ...tracking,
          price_thresholds: {
            max_price: effectiveMax ?? null,
            min_discount_percent: effectiveMin ?? 0,
          },
        },
      },
      {
        onSuccess: () => {
          toast.success('Settings saved — backend hot-reloads instantly');
          setMode(null);
          setMaxPrice('');
          setMinDiscount('');
        },
        onError: () => toast.error('Save failed'),
      },
    );
  };

  return (
    <div className="space-y-5">
      <SectionHeader title="Settings" subtitle="Live config — the backend hot-reloads these without a restart." />

      {/* Pipeline mode */}
      <div className="card p-4">
        <div className="mb-3 text-sm font-semibold">Purchase pipeline</div>
        <div className="grid gap-3 sm:grid-cols-3">
          {MODES.map((m) => (
            <button
              key={m.value}
              onClick={() => setMode(m.value)}
              className={`rounded-xl border p-3.5 text-left transition ${
                curMode === m.value
                  ? 'border-brand-500 bg-brand-50/70 ring-2 ring-brand-500/30 dark:bg-brand-500/10'
                  : 'border-slate-200 hover:border-slate-300 dark:border-slate-700'
              }`}
            >
              <div className="font-semibold">{m.label}</div>
              <div className="mt-1 text-xs leading-snug text-slate-500 dark:text-slate-400">{m.desc}</div>
            </button>
          ))}
        </div>
      </div>

      {/* Price thresholds */}
      <div className="card p-4">
        <div className="mb-3 text-sm font-semibold">Price & discount thresholds</div>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label">Max price per product (₹) — skip buying above this</label>
            <input
              value={maxPrice !== '' ? maxPrice : (tracking.price_thresholds?.max_price ?? '')}
              onChange={(e) => setMaxPrice(e.target.value.replace(/[^\d]/g, ''))}
              placeholder="Any"
              className="input"
            />
            <div className="mt-1 text-xs text-slate-400">Current: {tracking.price_thresholds?.max_price ? formatINR(tracking.price_thresholds.max_price) : 'none'}</div>
          </div>
          <div>
            <label className="label">Minimum discount to consider (%)</label>
            <input
              value={minDiscount !== '' ? minDiscount : (tracking.price_thresholds?.min_discount_percent ?? 0)}
              onChange={(e) => setMinDiscount(e.target.value.replace(/[^\d]/g, ''))}
              placeholder="0"
              className="input"
            />
          </div>
        </div>
        <div className="mt-4">
          <Button onClick={onSave} loading={save.isPending}>
            <Save className="h-4 w-4" /> Save settings
          </Button>
        </div>
      </div>

      {/* Monitoring */}
      <div className="card grid gap-3 p-4 sm:grid-cols-3">
        <div>
          <div className="label">Monitoring</div>
          <Badge tone={cfg.monitoring?.enabled ? 'green' : 'red'}>{cfg.monitoring?.enabled ? 'Enabled' : 'Disabled'}</Badge>
        </div>
        <div>
          <div className="label">Scan interval</div>
          <div className="text-sm font-medium">{cfg.monitoring?.default_scan_interval}s</div>
        </div>
        <div>
          <div className="label">Max retries</div>
          <div className="text-sm font-medium">{cfg.monitoring?.max_retries}</div>
        </div>
      </div>

      {/* Limits */}
      <div className="card grid gap-3 p-4 sm:grid-cols-2">
        <div>
          <div className="label">Daily purchase limit</div>
          <div className="text-sm font-medium">{pipeline.auto_buy_limits?.daily_purchase_limit} orders</div>
        </div>
        <div>
          <div className="label">Daily spend limit</div>
          <div className="text-sm font-medium">{formatINR(pipeline.auto_buy_limits?.daily_spend_limit)}</div>
        </div>
      </div>

      {/* Read-only: delivery + payment + tracking */}
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="card p-4">
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold"><Settings2 className="h-4 w-4" /> Delivery</div>
          {cfg.delivery?.addresses?.map((a) => (
            <div key={a.name} className="mb-2 rounded-lg bg-slate-50 p-2.5 text-xs dark:bg-slate-800/60">
              <div className="font-semibold">{a.name}{a.is_default ? ' (default)' : ''}</div>
              <div className="text-slate-500">{a.address}, {a.city} {a.state} — {a.pin_code}</div>
              {a.phone && <div className="text-slate-400">{a.phone}</div>}
            </div>
          ))}
        </div>

        <div className="card p-4">
          <div className="mb-2 text-sm font-semibold">Payment</div>
          <div className="text-sm">Method: <span className="font-medium">{cfg.payment?.method}</span></div>
          <div className="mt-1.5 text-xs text-slate-500">Saved cards: {cfg.payment?.saved_cards?.length ?? 0}</div>
          <ul className="mt-2 space-y-1 text-xs">
            {(cfg.payment?.saved_cards ?? []).map((c) => (
              <li key={c.last_four} className="flex items-center justify-between rounded bg-slate-50 px-2 py-1.5 dark:bg-slate-800/60">
                <span>{c.bank} ···· {c.last_four}</span>
                {c.is_default && <Badge tone="green">default</Badge>}
              </li>
            ))}
          </ul>
        </div>

        <div className="card p-4">
          <div className="mb-2 text-sm font-semibold">Tracking scope</div>
          <div className="mb-1 text-xs text-slate-500">Max tracked items: {tracking.max_items}</div>
          <div className="mb-1 text-xs text-slate-500">Categories:</div>
          <div className="flex flex-wrap gap-1">
            {(tracking.categories ?? []).map((c) => <Badge key={c} tone="slate">{c}</Badge>)}
          </div>
          <div className="mb-1 mt-2 text-xs text-slate-500">Brands:</div>
          <div className="flex flex-wrap gap-1">
            {(tracking.brands ?? []).map((b) => <Badge key={b} tone="blue">{b}</Badge>)}
          </div>
        </div>
      </div>
    </div>
  );
}
