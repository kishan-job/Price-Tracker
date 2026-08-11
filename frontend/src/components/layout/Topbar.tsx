import { useNavigate } from 'react-router-dom';
import { Menu, Moon, Pause, Play, Search, Square, Sun } from 'lucide-react';
import { useMonitor } from '../../context/MonitorContext';
import { usePauseMonitor, useResumeMonitor, useEmergencyStop } from '../../hooks';
import { useToast } from '../../context/ToastContext';
import { useWsStatus } from '../RealtimeBridge';
import { titleCase } from '../../lib/format';
import { Button } from '../ui/Button';
import { Badge } from '../ui/Badge';

const wsDot: Record<string, string> = {
  open: 'bg-emerald-500',
  connecting: 'bg-amber-400 animate-pulse-slow',
  closed: 'bg-red-500',
};

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const navigate = useNavigate();
  const toast = useToast();
  const { running, paused, mode, buyable } = useMonitor();
  const ws = useWsStatus();
  const pause = usePauseMonitor();
  const resume = useResumeMonitor();
  const stop = useEmergencyStop();

  const toggleMonitor = () => {
    if (running && !paused) {
      pause.mutate(undefined, { onSuccess: () => toast.info('Monitor paused') });
    } else {
      resume.mutate(undefined, { onSuccess: () => toast.success('Monitor resumed') });
    }
  };

  return (
    <header className="sticky top-0 z-30 flex items-center gap-3 border-b border-slate-200 bg-white/90 px-4 py-2.5 backdrop-blur dark:border-slate-800 dark:bg-slate-900/90">
      <button onClick={onMenu} className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden dark:hover:bg-slate-800">
        <Menu className="h-5 w-5" />
      </button>

      {/* Search shortcut */}
      <div className="relative hidden flex-1 max-w-md sm:block">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
        <input
          placeholder="Search products…  (Enter)"
          onKeyDown={(e) => {
            if (e.key === 'Enter') navigate(`/store?q=${encodeURIComponent((e.target as HTMLInputElement).value)}`);
          }}
          className="input pl-9"
        />
      </div>

      <div className="ml-auto flex items-center gap-2.5">
        {/* Theme toggle */}
        <button
          onClick={() => {
            const root = document.documentElement;
            const dark = root.classList.toggle('dark');
            localStorage.setItem('pt-theme', dark ? 'dark' : 'light');
          }}
          title="Toggle theme"
          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
        >
          {document.documentElement.classList.contains('dark') ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
        </button>

        {/* WS status */}
        <span className="hidden items-center gap-1.5 text-xs text-slate-500 sm:inline-flex dark:text-slate-400">
          <span className={`h-2 w-2 rounded-full ${wsDot[ws] ?? 'bg-slate-400'}`} />
          {titleCase(ws)}
        </span>

        {/* Mode badge */}
        <Badge tone={mode === 'AUTO_BUY' ? 'green' : mode === 'MANUAL_APPROVE' ? 'amber' : 'slate'} className="hidden md:inline-flex">
          {mode === 'MANUAL_APPROVE' ? 'Manual mode' : titleCase(mode.replace('_', ' '))}
        </Badge>
        {!buyable && mode === 'LIST_ONLY' && (
          <button onClick={() => navigate('/settings')} className="text-[11px] font-medium text-slate-400 underline-offset-2 hover:text-slate-600 hover:underline">
            Buying off — enable
          </button>
        )}

        {/* Pause / resume */}
        <Button variant="outline" size="sm" onClick={toggleMonitor} loading={pause.isPending || resume.isPending}>
          {running && !paused ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
          <span className="hidden sm:inline">{running && !paused ? 'Pause' : 'Resume'}</span>
        </Button>

        {/* Emergency stop */}
        <Button
          variant="ghost"
          size="sm"
          onClick={() => stop.mutate(undefined, { onSuccess: () => toast.error('Emergency stop engaged') })}
          title="Emergency stop"
          className="text-red-500 hover:bg-red-50 hover:text-red-600 dark:hover:bg-red-500/10"
        >
          <Square className="h-4 w-4" />
        </Button>
      </div>
    </header>
  );
}
