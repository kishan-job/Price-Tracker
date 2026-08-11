// WebSocket event types broadcast by the backend over /ws, with the human
// toast message + which query keys to invalidate when one arrives.

export const WS_EVENTS = {
  NEW_ORDER: 'NEW_ORDER',
  PURCHASE_FAILED: 'PURCHASE_FAILED',
  APPROVAL_REQUIRED: 'APPROVAL_REQUIRED',
  MANUAL_MATCH: 'MANUAL_MATCH',
  PRODUCT_MATCH: 'PRODUCT_MATCH',
  PRICE_ALERT: 'PRICE_ALERT',
  PRICE_APPROVAL_REQUIRED: 'PRICE_APPROVAL_REQUIRED',
  PRICE_APPROVAL_RESOLVED: 'PRICE_APPROVAL_RESOLVED',
  RESTOCK_ALERT: 'RESTOCK_ALERT',
  NEW_LISTING: 'NEW_LISTING',
  LIMIT_REACHED: 'LIMIT_REACHED',
  GROUP_DECLINED: 'GROUP_DECLINED',
  TEST_ALERT: 'TEST_ALERT',
  TEST_CHECKOUT: 'TEST_CHECKOUT',
  SEARCH_ALERT: 'SEARCH_ALERT',
} as const;

export type WsEventType = (typeof WS_EVENTS)[keyof typeof WS_EVENTS];

export interface WsEnvelope {
  type: WsEventType;
  data: unknown;
  timestamp: string;
}

export interface EventMeta {
  message: string;
  tone: 'success' | 'error' | 'info' | 'warn';
  invalidate?: string[];
}

export const EVENT_META: Record<string, EventMeta> = {
  [WS_EVENTS.NEW_ORDER]: {
    message: 'Order placed successfully',
    tone: 'success',
    invalidate: ['orders', 'orders-summary', 'wishlist'],
  },
  [WS_EVENTS.PURCHASE_FAILED]: {
    message: 'Purchase failed',
    tone: 'error',
    invalidate: ['errors', 'errors-summary'],
  },
  [WS_EVENTS.APPROVAL_REQUIRED]: {
    message: 'Buy awaiting approval',
    tone: 'warn',
    invalidate: ['products'],
  },
  [WS_EVENTS.MANUAL_MATCH]: { message: 'New manual match found', tone: 'info', invalidate: ['products'] },
  [WS_EVENTS.PRODUCT_MATCH]: { message: 'New product match', tone: 'info', invalidate: ['products'] },
  [WS_EVENTS.PRICE_ALERT]: { message: 'Price drop alert', tone: 'success', invalidate: ['products', 'analytics'] },
  [WS_EVENTS.PRICE_APPROVAL_REQUIRED]: { message: 'Price approval required', tone: 'warn', invalidate: ['products'] },
  [WS_EVENTS.PRICE_APPROVAL_RESOLVED]: { message: 'Price approval resolved', tone: 'info', invalidate: ['products'] },
  [WS_EVENTS.RESTOCK_ALERT]: { message: 'Back in stock!', tone: 'success', invalidate: ['watchlist', 'products'] },
  [WS_EVENTS.NEW_LISTING]: { message: 'New listing found', tone: 'info', invalidate: ['products'] },
  [WS_EVENTS.LIMIT_REACHED]: { message: 'Daily purchase/spend limit reached', tone: 'warn', invalidate: [] },
  [WS_EVENTS.GROUP_DECLINED]: { message: 'Group purchase declined', tone: 'warn', invalidate: ['orders', 'groups'] },
  [WS_EVENTS.TEST_ALERT]: { message: 'Test notification sent', tone: 'info', invalidate: [] },
  [WS_EVENTS.TEST_CHECKOUT]: { message: 'Test checkout complete', tone: 'info', invalidate: [] },
  [WS_EVENTS.SEARCH_ALERT]: { message: 'New match for saved search', tone: 'success', invalidate: ['searches'] },
};
