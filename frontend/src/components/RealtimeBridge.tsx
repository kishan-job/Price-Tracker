import { useEffect, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { wsClient } from '../lib/ws';
import { EVENT_META } from '../lib/events';
import { useToast } from '../context/ToastContext';

/**
 * Glue between the backend WebSocket and the app: every broadcast event is
 * turned into a toast and the affected TanStack Query keys are invalidated.
 * Also keeps the layout's connection status dot in sync via a custom event.
 */
export function RealtimeBridge() {
  const toast = useToast();
  const qc = useQueryClient();
  const [, setConn] = useState<string>('connecting');

  useEffect(() => {
    wsClient.onStatus = (s) => {
      setConn(s);
      window.dispatchEvent(new CustomEvent('ws-status', { detail: s }));
    };
    wsClient.connect();

    const offAll = wsClient.on('*', (_data, env) => {
      const meta = EVENT_META[env.type];
      if (meta) {
        toast.push(meta.message, meta.tone);
        meta.invalidate?.forEach((key) => qc.invalidateQueries({ queryKey: [key] }));
      }
    });

    return () => {
      offAll();
      wsClient.disconnect();
    };
  }, [toast, qc]);

  return null;
}

export function useWsStatus(): string {
  const [status, setStatus] = useState<string>(wsClient.status);
  useEffect(() => {
    const handler = (e: Event) => setStatus((e as CustomEvent).detail as string);
    window.addEventListener('ws-status', handler);
    setStatus(wsClient.status);
    return () => window.removeEventListener('ws-status', handler);
  }, []);
  return status;
}
