// WebSocket client with auto-reconnect + typed event subscription.
// The backend broadcasts { type, data, timestamp } over /ws.

import { WsEnvelope, WsEventType } from './events';

const WS_URL = import.meta.env.VITE_WS_URL ?? '/ws';

type Handler = (data: unknown, env: WsEnvelope) => void;

class WsClient {
  private ws: WebSocket | null = null;
  private handlers = new Map<string, Set<Handler>>();
  private retry = 0;
  private stopped = false;
  status: 'connecting' | 'open' | 'closed' = 'connecting';
  onStatus?: (s: 'connecting' | 'open' | 'closed') => void;

  connect() {
    this.stopped = false;
    this._open();
  }

  private _open() {
    this.status = 'connecting';
    this.onStatus?.(this.status);
    const url = wsUrl();
    const ws = new WebSocket(url);
    this.ws = ws;

    ws.onopen = () => {
      this.retry = 0;
      this.status = 'open';
      this.onStatus?.(this.status);
    };

    ws.onmessage = (ev) => {
      try {
        const env = JSON.parse(ev.data) as WsEnvelope;
        this.handlers.get(env.type)?.forEach((h) => h(env.data, env));
        this.handlers.get('*')?.forEach((h) => h(env.data, env));
      } catch {
        /* ignore malformed */
      }
    };

    ws.onclose = () => {
      this.status = 'closed';
      this.onStatus?.(this.status);
      if (this.stopped) return;
      const delay = Math.min(15000, 500 * 2 ** this.retry);
      this.retry += 1;
      setTimeout(() => this._open(), delay);
    };

    ws.onerror = () => {
      ws.close();
    };
  }

  on(type: WsEventType | '*', handler: Handler): () => void {
    if (!this.handlers.has(type)) this.handlers.set(type, new Set());
    this.handlers.get(type)!.add(handler);
    return () => this.handlers.get(type)?.delete(handler);
  }

  send(msg: string) {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(msg);
  }

  disconnect() {
    this.stopped = true;
    this.ws?.close();
  }
}

function wsUrl(): string {
  if (WS_URL.startsWith('ws') || WS_URL.startsWith('http')) return WS_URL;
  const proto = location.protocol === 'https:' ? 'wss' : 'ws';
  return `${proto}://${location.host}${WS_URL}`;
}

export const wsClient = new WsClient();
