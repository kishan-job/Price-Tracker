// Domain models mirroring the backend JSON schemas.

export type Platform = 'flipkart' | 'amazon' | 'myntra' | 'ajio';
export type PipelineMode = 'AUTO_BUY' | 'MANUAL_APPROVE' | 'LIST_ONLY';
export type OrderStatus = 'PLACED' | 'CANCELLED' | 'FAILED' | 'PENDING';
export type GroupMode = 'AUTO_GROUP' | 'MANUAL_APPROVE_GROUP' | 'DISABLED';

export interface Product {
  id: string;
  platform: Platform;
  title: string;
  url?: string | null;
  image_url?: string | null;
  current_price?: number | null;
  original_price?: number | null;
  max_price?: number | null;
  min_discount_percent?: number | null;
  discount_percent?: number | null;
  claim_percent?: number;
  brand?: string;
  category?: string;
  size_variant?: string | null;
  inventory_status?: string;
  in_stock?: boolean;
  lightning_deal?: boolean;
  total_time?: number;
  time_remaining?: number;
  watch_for_restock?: boolean;
  added_at?: string;
}

export interface SearchFilters {
  max_price?: number | null;
  min_discount_percent?: number | null;
}

export interface SearchResult {
  results: Product[];
  count: number;
  filters?: SearchFilters;
}

export interface Order {
  order_id: string;
  platform: Platform;
  product_id?: string;
  product_name: string;
  product_url?: string | null;
  image_url?: string | null;
  original_price?: number;
  purchase_price?: number;
  discount_percent?: number;
  size_variant?: string | null;
  payment_method?: string;
  delivery_estimate?: string;
  status: OrderStatus;
  timestamp: string;
  cancellation_window_minutes?: number;
  cancellable?: boolean;
  refund_amount?: number | null;
  refund_note?: string;
  notes?: string[];
}

export interface OrderDetail extends Order {
  platform_name?: Platform;
}

export interface OrderSummary {
  total_orders: number;
  placed: number;
  cancelled: number;
  failed: number;
  total_spent: number;
  total_saved: number;
  average_discount: number;
  by_platform: Record<string, { count: number; spent: number }>;
}

export interface WishlistItem extends Product {
  wishlisted_at?: string;
}

export interface WatchlistItem {
  product_id: string;
  title?: string;
  platform: Platform;
  expected_price?: number;
  size_variant?: string;
  status?: string;
  auto_buy_on_restock?: boolean;
  notify?: boolean;
  last_checked?: string;
  added_at?: string;
}

export interface PricePoint {
  price: number;
  timestamp: string;
  platform?: string;
}

export interface FailureRecord {
  id: string;
  reason: string;
  stage?: string;
  message?: string;
  platform?: Platform;
  product_id?: string;
  product_name?: string;
  timestamp: string;
  retryable?: boolean;
}

export interface LightningDeal {
  product_id: string;
  title: string;
  platform: Platform;
  current_price: number;
  original_price: number;
  discount_percent: number;
  claim_percent: number;
  time_remaining: number;
  total_time: number;
  priority_score: number;
  high_priority: boolean;
}

// --- Additive features ---
export interface CatalogItem extends Product {
  in_stock?: boolean;
}

export interface CompareBest {
  platform?: Platform;
  price?: number | null;
  discount_percent?: number | null;
}

export interface CompareGroup {
  key: string;
  items: CatalogItem[];
  best: CompareBest | null;
}

export interface CompareResult {
  query: string;
  groups: CompareGroup[];
  count: number;
}

export interface SavedSearch {
  id: string;
  name: string;
  query: string;
  platform?: Platform | 'all' | null;
  max_price?: number | null;
  min_discount_percent?: number | null;
  notify?: boolean;
  last_run_at?: string | null;
  last_match_count?: number;
  created_at?: string;
}

export interface Account {
  id: string;
  label: string;
  enabled: boolean;
  window_minutes: number;
  max_consecutive: number;
  cod_used_in_window: number;
  cod_remaining: number;
  blocked: boolean;
  shadow_banned: boolean;
}

export interface AccountsResult {
  accounts: Account[];
  cod_velocity: {
    enabled: boolean;
    max_consecutive: number;
    window_minutes: number;
    shadow_ban_cooldown_minutes: number;
    prepaid_fallback: boolean;
  };
}

export interface Health {
  status: string;
  monitor_running: boolean;
  monitor_paused: boolean;
  tracked_products: number;
}

export interface GroupStatus {
  enabled: boolean;
  mode: GroupMode;
  pool: {
    items: Product[];
    total_value: number;
    target_count: number;
  };
  pending_groups: Array<{
    group_id: string;
    title: string;
    items: Product[];
    subtotal: number;
    discount: number;
    final_total: number;
    savings_percent: number;
    expires_at: string;
  }>;
  matching_items: Product[];
}

export interface CouponCatalog {
  catalog: Array<{
    code: string;
    name: string;
    description: string;
    min_order: number;
    max_discount: number | null;
    requires_bank: string | null;
    type: string;
    savings: number;
    applicable: boolean;
  }>;
  applied: Array<{ code: string; name: string; savings: number }>;
  failed: Array<{ code: string; reason: string }>;
  best_coupon: string | null;
  best_savings: number;
  summary: {
    cart_total: number;
    coupon_savings: number;
    final_total: number;
    total_savings_percent: number;
  };
}

export interface ErrorSummary {
  summary: {
    total_attempts: number;
    successful: number;
    failed: number;
    success_rate: number;
    by_reason: Array<{ reason: string; count: number }>;
    retryable_count: number;
    window_days: number;
  };
}

export interface AppConfig {
  app?: {
    name: string;
    port: number;
    version: string;
  };
  monitoring?: {
    enabled: boolean;
    paused: boolean;
    default_scan_interval: number;
    max_retries: number;
    timeout_seconds: number;
    request_delay_ms: number;
  };
  pipeline?: {
    mode: PipelineMode;
    auto_buy_limits?: { daily_purchase_limit: number; daily_spend_limit: number };
    price_tolerance_percent?: number;
    auto_abort_on_price_change?: boolean;
    price_approval?: { timeout_seconds: number; suppress_minutes: number };
  };
  scenarios?: Record<string, unknown>;
  platforms?: Record<string, { enabled: boolean; base_url: string }>;
  tracking?: {
    max_items: number;
    categories: string[];
    brands: string[];
    size_matrix: Record<string, string[]>;
    prioritize_high_claim_deals?: boolean;
    price_thresholds?: { max_price: number | null; min_discount_percent: number };
  };
  delivery?: {
    pin_code: string;
    addresses: Array<{
      name: string;
      pin_code: string;
      address: string;
      city?: string;
      state?: string;
      phone?: string;
      is_default?: boolean;
    }>;
    platform_defaults?: Record<string, number>;
  };
  accounts?: Array<Record<string, unknown>>;
  payment?: {
    method: string;
    saved_cards: Array<{ bank: string; card_type: string; last_four: string; is_default?: boolean }>;
  };
  notifications?: Record<string, unknown>;
  group_purchases?: Record<string, unknown>;
}
