import { createContext, useCallback, useContext, useRef, useState, ReactNode } from 'react';
import { CheckCircle2, XCircle, Info, AlertTriangle } from 'lucide-react';

type Tone = 'success' | 'error' | 'info' | 'warn';
interface ToastItem {
  id: number;
  message: string;
  tone: Tone;
}

interface ToastApi {
  push: (message: string, tone?: Tone) => void;
  success: (m: string) => void;
  error: (m: string) => void;
  info: (m: string) => void;
  warn: (m: string) => void;
}

const ToastContext = createContext<ToastApi | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const idRef = useRef(0);

  const remove = useCallback((id: number) => {
    setToasts((t) => t.filter((x) => x.id !== id));
  }, []);

  const push = useCallback(
    (message: string, tone: Tone = 'info') => {
      const id = ++idRef.current;
      setToasts((t) => [...t.slice(-4), { id, message, tone }]);
      setTimeout(() => remove(id), 4200);
    },
    [remove],
  );

  const api: ToastApi = {
    push,
    success: (m) => push(m, 'success'),
    error: (m) => push(m, 'error'),
    info: (m) => push(m, 'info'),
    warn: (m) => push(m, 'warn'),
  };

  const icon = (tone: Tone) =>
    tone === 'success' ? (
      <CheckCircle2 className="h-5 w-5 text-emerald-500" />
    ) : tone === 'error' ? (
      <XCircle className="h-5 w-5 text-red-500" />
    ) : tone === 'warn' ? (
      <AlertTriangle className="h-5 w-5 text-amber-500" />
    ) : (
      <Info className="h-5 w-5 text-sky-500" />
    );

  const bar = (tone: Tone) =>
    tone === 'success'
      ? 'border-emerald-200 bg-emerald-50 dark:border-emerald-900 dark:bg-emerald-950'
      : tone === 'error'
        ? 'border-red-200 bg-red-50 dark:border-red-900 dark:bg-red-950'
        : tone === 'warn'
          ? 'border-amber-200 bg-amber-50 dark:border-amber-900 dark:bg-amber-950'
          : 'border-sky-200 bg-sky-50 dark:border-sky-900 dark:bg-sky-950';

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div
        role="status"
        aria-live="polite"
        className="pointer-events-none fixed right-4 top-4 z-[100] flex w-[calc(100vw-2rem)] max-w-sm flex-col gap-2"
      >
        {toasts.map((t) => (
          <button
            key={t.id}
            onClick={() => remove(t.id)}
            className={`pointer-events-auto flex items-start gap-3 rounded-lg border px-3 py-2.5 text-left text-sm shadow-lg ${bar(t.tone)}`}
          >
            {icon(t.tone)}
            <span className="flex-1 text-slate-800 dark:text-slate-100">{t.message}</span>
          </button>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastApi {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within ToastProvider');
  return ctx;
}
