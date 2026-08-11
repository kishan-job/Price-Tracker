// Indian e-commerce formatting helpers.

const INR = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  maximumFractionDigits: 0,
});

const NUM = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 });

export function formatINR(value?: number | null): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return INR.format(value);
}

export function formatNum(value?: number | null): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—';
  return NUM.format(value);
}

export function formatPercent(value?: number | null): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '';
  return `${Math.round(value)}%`;
}

export function discountOf(p?: { original_price?: number | null; current_price?: number | null } | null): number {
  if (!p) return 0;
  const o = p.original_price;
  const c = p.current_price;
  if (!o || !c || o <= 0) return 0;
  return Math.round(((o - c) / o) * 100);
}

export function formatDate(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
}

export function timeAgo(iso?: string | null): string {
  if (!iso) return '—';
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return iso;
  const s = Math.max(0, Math.floor((Date.now() - then) / 1000));
  if (s < 60) return 'just now';
  const m = Math.floor(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}h ago`;
  const d = Math.floor(h / 24);
  return `${d}d ago`;
}

export function formatCountdown(seconds?: number): string {
  if (seconds === null || seconds === undefined || seconds <= 0) return 'window closed';
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = Math.floor(seconds % 60);
  const pad = (n: number) => String(n).padStart(2, '0');
  return h > 0 ? `${h}:${pad(m)}:${pad(s)}` : `${m}:${pad(s)}`;
}

/** Shorten a long title to `max` chars with ellipsis. */
export function clampTitle(title: string, max = 60): string {
  if (!title) return '';
  return title.length > max ? title.slice(0, max - 1).trimEnd() + '…' : title;
}

export function titleCase(s?: string): string {
  if (!s) return '';
  return s
    .replace(/[_-]+/g, ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function platformColor(platform: string): string {
  switch (platform) {
    case 'flipkart':
      return 'bg-blue-600';
    case 'amazon':
      return 'bg-amber-500';
    case 'myntra':
      return 'bg-pink-600';
    case 'ajio':
      return 'bg-violet-600';
    default:
      return 'bg-slate-500';
  }
}
