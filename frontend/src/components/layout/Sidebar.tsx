import { NavLink, Link } from 'react-router-dom';
import {
  LayoutDashboard,
  ShoppingBag,
  GitCompareArrows,
  Star,
  ClipboardList,
  Eye,
  Search as SearchIcon,
  Zap,
  Users,
  TicketPercent,
  UserCircle,
  BarChart3,
  AlertTriangle,
  Settings,
  ShoppingCart,
  X,
} from 'lucide-react';
import { useOrders, useWishlist, useWatchlist } from '../../hooks';

export function Sidebar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { data: orders } = useOrders();
  const { data: wishlist } = useWishlist();
  const { data: watchlist } = useWatchlist();

  const items: {
    to: string;
    label: string;
    icon: React.ElementType;
    badge?: number;
    end?: boolean;
  }[] = [
    { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
    { to: '/store', label: 'Store', icon: ShoppingBag },
    { to: '/compare', label: 'Compare Prices', icon: GitCompareArrows },
    { to: '/wishlist', label: 'Wishlist', icon: Star, badge: wishlist?.count },
    { to: '/orders', label: 'Orders', icon: ClipboardList, badge: orders?.count },
    { to: '/watchlist', label: 'Restock Watch', icon: Eye, badge: watchlist?.watchlist.length },
    { to: '/searches', label: 'Saved Searches', icon: SearchIcon },
    { to: '/deals', label: 'Lightning Deals', icon: Zap },
    { to: '/groups', label: 'Group Buys', icon: Users },
    { to: '/coupons', label: 'Coupons', icon: TicketPercent },
    { to: '/accounts', label: 'Accounts', icon: UserCircle },
    { to: '/analytics', label: 'Analytics', icon: BarChart3 },
    { to: '/errors', label: 'Failed Log', icon: AlertTriangle },
    { to: '/settings', label: 'Settings', icon: Settings },
  ];

  const inner = (
    <>
      <div className="flex items-center justify-between px-5 py-4">
        <Link to="/" className="flex items-center gap-2.5" onClick={onClose}>
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white shadow-md shadow-brand-600/30">
            <ShoppingCart className="h-5 w-5" />
          </span>
          <div>
            <div className="text-base font-bold leading-tight text-slate-900 dark:text-white">PriceTracker</div>
            <div className="text-[11px] leading-tight text-slate-500 dark:text-slate-400">Auto-buy & deals</div>
          </div>
        </Link>
        <button onClick={onClose} className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 lg:hidden dark:hover:bg-slate-800">
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 pb-4">
        {items.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={onClose}
            className={({ isActive }) =>
              `group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                isActive
                  ? 'bg-brand-600 text-white shadow-sm shadow-brand-600/25'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800 dark:hover:text-white'
              }`
            }
          >
            <item.icon className="h-[18px] w-[18px] shrink-0" />
            <span className="flex-1">{item.label}</span>
            {item.badge != null && item.badge > 0 && (
              <span className="rounded-full bg-brand-100 px-1.5 py-0.5 text-[10px] font-bold text-brand-700 group-[.bg-brand-600]:bg-white/20 group-[.bg-brand-600]:text-white dark:bg-brand-500/20 dark:text-brand-300">
                {item.badge}
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-slate-200 px-5 py-3 text-[11px] text-slate-400 dark:border-slate-800 dark:text-slate-500">
        v1.0 · Backend :8001
      </div>
    </>
  );

  return (
    <>
      {/* Mobile drawer */}
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-slate-950/50" onClick={onClose} />
          <aside className="absolute inset-y-0 left-0 flex w-72 flex-col bg-white shadow-2xl dark:bg-slate-900">{inner}</aside>
        </div>
      )}
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-slate-200 bg-white lg:flex dark:border-slate-800 dark:bg-slate-900">
        {inner}
      </aside>
    </>
  );
}
