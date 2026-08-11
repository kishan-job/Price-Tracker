import { Link, useNavigate } from 'react-router-dom';
import {
  ShoppingBag, ClipboardList, Wallet, PiggyBank, Zap, Activity, Pause,
  CheckCircle2, XCircle, ArrowRight, ShieldCheck, PackageSearch,
} from 'lucide-react';
import { useDeals, useOrderSummary, useProducts, useWishlist } from '../hooks';
import { useMonitor } from '../context/MonitorContext';
import { formatINR } from '../lib/format';
import { StatCard } from '../components/ui/StatCard';
import { Badge } from '../components/ui/Badge';
import { Button } from '../components/ui/Button';
import { SectionHeader } from '../components/ui/SectionHeader';
import { DealsGrid } from '../components/deals/DealsGrid';
import { ProductGridSkeleton } from '../components/ui/Skeleton';

const quickActions = [
  { to: '/store', label: 'Browse Store', icon: ShoppingBag, desc: 'Search & filter across all platforms' },
  { to: '/compare', label: 'Compare Prices', icon: PackageSearch, desc: 'Find the best deal for a product' },
  { to: '/orders', label: 'View Orders', icon: ClipboardList, desc: 'Track, cancel or review purchases' },
  { to: '/wishlist', label: 'Wishlist', icon: PiggyBank, desc: 'Items you are watching' },
];

export function DashboardPage() {
  const navigate = useNavigate();
  const { data: products } = useProducts();
  const { data: orders } = useOrderSummary();
  const { data: deals } = useDeals();
  const { data: wishlist } = useWishlist();
  const { running, paused, mode, health } = useMonitor();

  return (
    <div className="space-y-6">
      {/* Hero */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-brand-600 via-brand-500 to-amber-500 p-6 text-white sm:p-8">
        <div className="relative z-10 max-w-2xl">
          <Badge className="mb-3 bg-white/20 text-white ring-white/30">PriceTracker {mode.replace('_', ' ')}</Badge>
          <h1 className="text-2xl font-bold sm:text-3xl">Never miss a price drop.</h1>
          <p className="mt-2 text-sm text-white/85 sm:text-base">
            Track products across Flipkart, Amazon, Myntra & AJIO — the monitor auto-buys or flags deals within your budget.
          </p>
          <div className="mt-5 flex flex-wrap gap-2.5">
            <Button onClick={() => navigate('/store')} className="bg-white text-brand-700 hover:bg-white/90">
              <ShoppingBag className="h-4 w-4" /> Shop now
            </Button>
            <Button variant="outline" onClick={() => navigate('/compare')} className="border-white/40 bg-transparent text-white hover:bg-white/10">
              Compare prices <ArrowRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
        <Zap className="pointer-events-none absolute -right-8 -top-8 h-48 w-48 rotate-12 text-white/10" />
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label="Tracked products" value={products?.count ?? '—'} sub={`${wishlist?.count ?? 0} wishlisted`} icon={<ShoppingBag className="h-5 w-5" />} accent="brand" />
        <StatCard label="Orders placed" value={orders?.placed ?? '—'} sub={`${orders?.total_orders ?? 0} total`} icon={<CheckCircle2 className="h-5 w-5" />} accent="green" />
        <StatCard label="Total spent" value={orders ? formatINR(orders.total_spent) : '—'} icon={<Wallet className="h-5 w-5" />} accent="blue" />
        <StatCard label="Total saved" value={orders ? formatINR(orders.total_saved) : '—'} sub={orders ? `avg ${orders.average_discount}% off` : undefined} icon={<PiggyBank className="h-5 w-5" />} accent="green" />
      </div>

      {/* Monitor status + quick actions */}
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="card p-4 lg:col-span-1">
          <SectionHeader title="Monitor" subtitle={health ? `${health.tracked_products} tracked products` : '…'} />
          <div className="flex items-center gap-3 rounded-xl border border-slate-200 p-3 dark:border-slate-700">
            <span className={`flex h-10 w-10 items-center justify-center rounded-full ${running ? 'bg-emerald-100 text-emerald-600 dark:bg-emerald-500/20' : 'bg-amber-100 text-amber-600 dark:bg-amber-500/20'}`}>
              {running ? <Activity className="h-5 w-5" /> : <Pause className="h-5 w-5" />}
            </span>
            <div className="flex-1">
              <div className="font-semibold">{running ? (paused ? 'Paused' : 'Monitoring') : 'Stopped'}</div>
              <div className="text-xs text-slate-400">{mode.replace('_', ' ')} pipeline</div>
            </div>
            <Badge tone={running ? (paused ? 'amber' : 'green') : 'red'}>{running ? (paused ? 'paused' : 'live') : 'off'}</Badge>
          </div>
          <div className="mt-3 grid grid-cols-2 gap-2">
            <Button variant="outline" size="sm" onClick={() => navigate('/settings')}>
              <Pause className="h-4 w-4" /> Pause
            </Button>
            <Button variant="outline" size="sm" onClick={() => navigate('/errors')}>
              <XCircle className="h-4 w-4" /> Failed log
            </Button>
          </div>
        </div>

        <div className="card p-4 lg:col-span-2">
          <SectionHeader title="Quick actions" subtitle="Jump straight to the tools you use most" />
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {quickActions.map((a) => (
              <Link key={a.to} to={a.to} className="group rounded-xl border border-slate-200 p-3 transition hover:border-brand-300 hover:bg-brand-50/50 dark:border-slate-700 dark:hover:bg-brand-500/5">
                <a.icon className="mb-2 h-6 w-6 text-brand-600 dark:text-brand-400" />
                <div className="text-sm font-semibold text-slate-800 group-hover:text-brand-700 dark:text-slate-100">{a.label}</div>
                <div className="mt-0.5 text-[11px] leading-snug text-slate-400">{a.desc}</div>
              </Link>
            ))}
          </div>
        </div>
      </div>

      {/* Deals strip */}
      <div>
        <SectionHeader
          title="⚡ Lightning deals"
          subtitle="Time-limited offers with highest claim priority first"
          action={<Link to="/deals" className="link inline-flex items-center gap-1 text-sm">See all <ArrowRight className="h-4 w-4" /></Link>}
        />
        {deals ? <DealsGrid deals={deals} horizontal /> : <ProductGridSkeleton count={4} />}
      </div>

      {/* Platform health strip */}
      <div className="card p-4">
        <SectionHeader title="Platform health" subtitle="Live checkout readiness" />
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {(['flipkart', 'amazon', 'myntra', 'ajio'] as const).map((p) => (
            <div key={p} className="flex items-center gap-2 rounded-lg bg-slate-50 p-3 dark:bg-slate-800/60">
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-500" />
              <span className="text-sm font-medium capitalize text-slate-700 dark:text-slate-200">{p}</span>
              <ShieldCheck className="ml-auto h-4 w-4 text-emerald-500" />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
