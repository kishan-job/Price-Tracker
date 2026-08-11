// Data hooks + mutations built on TanStack Query. One hook per domain.
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './lib/api';
import type {
  AccountsResult,
  AppConfig,
  CompareResult,
  CouponCatalog,
  ErrorSummary,
  FailureRecord,
  GroupStatus,
  Health,
  LightningDeal,
  Order,
  OrderDetail,
  OrderSummary,
  Platform,
  Product,
  SavedSearch,
  SearchResult,
  WatchlistItem,
  WishlistItem,
} from './lib/types';

// ---------- Reads ----------
export function useHealth() {
  return useQuery({
    queryKey: ['health'],
    queryFn: () => api.get<Health>('/health'),
    refetchInterval: 5000,
  });
}

export function useProducts() {
  return useQuery({
    queryKey: ['products'],
    queryFn: () => api.get<{ products: Product[]; count: number }>('/products'),
  });
}

export function useProductSearch(platform: Platform, query: string, maxPrice?: number, minDiscount?: number) {
  return useQuery({
    queryKey: ['products', 'search', platform, query, maxPrice, minDiscount],
    queryFn: () =>
      api.post<SearchResult>('/products/search', {
        platform,
        query,
        max_price: maxPrice ?? null,
        min_discount_percent: minDiscount ?? null,
      }),
    enabled: query.trim().length > 0,
  });
}

export function useCatalog(params: { platform?: string; query?: string; maxPrice?: number; minDiscount?: number }) {
  const qs = new URLSearchParams();
  if (params.platform) qs.set('platform', params.platform);
  if (params.query) qs.set('query', params.query);
  if (params.maxPrice != null) qs.set('max_price', String(params.maxPrice));
  if (params.minDiscount != null) qs.set('min_discount_percent', String(params.minDiscount));
  const str = qs.toString();
  return useQuery({
    queryKey: ['catalog', str],
    queryFn: () => api.get<SearchResult>(`/catalog${str ? `?${str}` : ''}`),
  });
}

export function useCompare(query: string) {
  return useQuery({
    queryKey: ['catalog', 'compare', query],
    queryFn: () => api.get<CompareResult>(`/catalog/compare?query=${encodeURIComponent(query)}`),
    enabled: query.trim().length > 0,
  });
}

export function useProductHistory(id: string, days = 30) {
  return useQuery({
    queryKey: ['products', id, 'history', days],
    queryFn: () => api.get<{ product_id: string; history: Array<{ price: number; timestamp: string }> }>(`/products/${id}/history?days=${days}`),
    enabled: !!id,
  });
}

export function useProductDetail(platform: string, id: string) {
  return useQuery({
    queryKey: ['products', 'detail', platform, id],
    queryFn: () => api.get<{ product: Product; history: Array<{ price: number; timestamp: string }> }>(`/products/${platform}/${encodeURIComponent(id)}`),
    enabled: !!platform && !!id,
  });
}

export function useOrders(status?: string) {
  return useQuery({
    queryKey: ['orders', status ?? 'all'],
    queryFn: () => api.get<{ orders: Order[]; count: number }>(`/orders${status ? `?status=${status}` : ''}`),
    refetchInterval: 15000,
  });
}

export function useOrderSummary() {
  return useQuery({
    queryKey: ['orders-summary'],
    queryFn: () => api.get<OrderSummary>('/orders/summary'),
    refetchInterval: 20000,
  });
}

export function useOrderDetail(id: string) {
  return useQuery({
    queryKey: ['orders', id],
    queryFn: () => api.get<{ order: OrderDetail }>(`/orders/${id}`),
    enabled: !!id,
  });
}

export function useWishlist() {
  return useQuery({
    queryKey: ['wishlist'],
    queryFn: () => api.get<{ wishlist: WishlistItem[]; count: number }>('/wishlist'),
  });
}

export function useWatchlist() {
  return useQuery({
    queryKey: ['watchlist'],
    queryFn: () => api.get<{ watchlist: WatchlistItem[]; count: number }>('/watchlist'),
  });
}

export function useDeals() {
  return useQuery({
    queryKey: ['deals'],
    queryFn: () => api.get<LightningDeal[]>('/deals'),
  });
}

export function useConfig() {
  return useQuery({
    queryKey: ['config'],
    queryFn: () => api.get<AppConfig>('/config'),
  });
}

export function useSearches() {
  return useQuery({
    queryKey: ['searches'],
    queryFn: () => api.get<{ searches: SavedSearch[] }>('/searches'),
  });
}

export function useAccounts() {
  return useQuery({
    queryKey: ['accounts'],
    queryFn: () => api.get<AccountsResult>('/accounts'),
  });
}

export function useErrors() {
  return useQuery({
    queryKey: ['errors'],
    queryFn: () => api.get<{ errors: FailureRecord[]; count: number }>('/errors'),
  });
}

export function useErrorSummary() {
  return useQuery({
    queryKey: ['errors-summary'],
    queryFn: () => api.get<ErrorSummary>('/errors/summary?days=7'),
  });
}

export function useGroups() {
  return useQuery({
    queryKey: ['groups'],
    queryFn: () => api.get<GroupStatus>('/groups/status'),
  });
}

export function useCoupons(platform: Platform) {
  return useQuery({
    queryKey: ['coupons', platform],
    queryFn: () => api.get<CouponCatalog>(`/coupons/${platform}`),
  });
}

// ---------- Mutations ----------
function useInvMutations() {
  const qc = useQueryClient();
  const invalidate = (...keys: string[]) =>
    keys.forEach((k) => {
      qc.invalidateQueries({ queryKey: [k] });
    });
  return { qc, invalidate };
}

export function useBuyNow() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: { platform: Platform; product_id: string; size?: string | null }) =>
      api.post<{ success: boolean; message?: string; order?: Order; error?: unknown }>('/approve-buy', body),
    onSuccess: () => {
      invalidate('products', 'orders', 'orders-summary', 'wishlist');
    },
  });
}

export function useCancelOrder() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (orderId: string) => api.post<{ success: boolean; order?: Order }>(`/orders/cancel/${orderId}`),
    onSuccess: () => invalidate('orders', 'orders-summary'),
  });
}

export function useRemoveProduct() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (p: { id: string; platform: Platform }) => api.del(`/products/${encodeURIComponent(p.id)}?platform=${p.platform}`),
    onSuccess: () => invalidate('products', 'catalog', 'deals'),
  });
}

export function useTrackProduct() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: { platform: Platform; product_id: string; max_price?: number | null; watch_for_restock?: boolean }) =>
      api.post<{ success: boolean; message?: string; product?: Product }>('/products', body),
    onSuccess: () => invalidate('products', 'catalog'),
  });
}

export function useAddWishlist() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: { platform: Platform; product_id: string }) => api.post('/wishlist', body),
    onSuccess: () => invalidate('wishlist'),
  });
}

export function useRemoveWishlist() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: { platform: Platform; product_id: string }) =>
      api.del(`/wishlist/${body.platform}/${encodeURIComponent(body.product_id)}`),
    onSuccess: () => invalidate('wishlist'),
  });
}

export function useAddWatchlist() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: { product_id: string; platform: Platform; expected_price?: number; auto_buy_on_restock?: boolean }) =>
      api.post<{ success: boolean; entry?: WatchlistItem }>('/watchlist', body),
    onSuccess: () => invalidate('watchlist'),
  });
}

export function useUpdateWatchlist() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: { id: string; notify?: boolean; auto_buy_on_restock?: boolean }) =>
      api.patch(`/watchlist/${encodeURIComponent(body.id)}`, { notify: body.notify, auto_buy_on_restock: body.auto_buy_on_restock }),
    onSuccess: () => invalidate('watchlist'),
  });
}

export function useRemoveWatchlist() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (id: string) => api.del(`/watchlist/${encodeURIComponent(id)}`),
    onSuccess: () => invalidate('watchlist'),
  });
}

export function useSaveSearch() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: Partial<SavedSearch>) => api.post<{ success: boolean; search: SavedSearch }>('/searches', body),
    onSuccess: () => invalidate('searches'),
  });
}

export function useDeleteSearch() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (id: string) => api.del(`/searches/${id}`),
    onSuccess: () => invalidate('searches'),
  });
}

export function useRunSearch() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (id: string) => api.post<{ success: boolean; count: number; new_matches: number; results: Product[] }>(`/searches/${id}/run`),
    onSuccess: () => invalidate('searches'),
  });
}

export function usePauseMonitor() {
  const { invalidate } = useInvMutations();
  return useMutation({ mutationFn: () => api.post('/monitor/pause'), onSuccess: () => invalidate('health') });
}

export function useResumeMonitor() {
  const { invalidate } = useInvMutations();
  return useMutation({ mutationFn: () => api.post('/monitor/resume'), onSuccess: () => invalidate('health') });
}

export function useEmergencyStop() {
  const { invalidate } = useInvMutations();
  return useMutation({ mutationFn: () => api.post('/monitor/emergency-stop'), onSuccess: () => invalidate('health', 'config') });
}

export function useTestCheckout() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: () => api.post<{ success: boolean; all_gates_passed?: boolean; stages?: Array<Record<string, unknown>> }>('/monitor/test-checkout'),
    onSuccess: () => invalidate('products', 'orders'),
  });
}

export function useTestNotification() {
  return useMutation({
    mutationFn: () => api.post<{ success: boolean; channels: Record<string, boolean> }>('/notifications/test'),
  });
}

export function useRetryError() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (id: string) => api.post<{ success: boolean }>(`/errors/${id}/retry`),
    onSuccess: () => invalidate('errors', 'errors-summary', 'orders'),
  });
}

export function useClearErrors() {
  const { invalidate } = useInvMutations();
  return useMutation({ mutationFn: () => api.del('/errors'), onSuccess: () => invalidate('errors', 'errors-summary') });
}

export function useSaveConfig() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (cfg: Partial<AppConfig>) => api.put<{ success: boolean }>('/config/full', cfg),
    onSuccess: () => invalidate('config', 'health'),
  });
}

export function useApplyCoupon() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: { platform: Platform; code: string; cart_total?: number }) =>
      api.post<{ applied: boolean; error?: string | null }>('/coupons/apply', body),
    onSuccess: (_res, vars) => invalidate('coupons', String(vars.platform)),
  });
}

export function useClearCoupons() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: { platform: Platform; cart_total?: number }) => api.post('/coupons/clear', body),
    onSuccess: (_res, vars) => invalidate('coupons', String(vars.platform)),
  });
}

export function useAddGroupItem() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: { product_id: string; platform: Platform; title?: string; current_price?: number; category?: string }) =>
      api.post<{ success: boolean }>('/groups/pool/add', body),
    onSuccess: () => invalidate('groups'),
  });
}

export function useApproveGroup() {
  const { invalidate } = useInvMutations();
  return useMutation({
    mutationFn: (body: { group_id: string; approved: boolean }) => api.post<{ success: boolean }>(`/groups/${body.group_id}/approve`, { approved: body.approved }),
    onSuccess: () => invalidate('groups', 'orders'),
  });
}
