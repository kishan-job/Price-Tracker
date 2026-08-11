// Client-side filter + sort for ANY product list — used by the Store grid
// (tracked products) AND by live search results / catalog browse / compare.
// Instant, no round-trip: platform, category, brand, price ≤, discount ≥,
// in-stock, plus price/discount/newest sorting.

import { useMemo, useState } from 'react';
import { Product } from './types';
import { discountOf } from './format';

export type SortKey = 'featured' | 'price-asc' | 'price-desc' | 'discount' | 'newest';

export interface FilterState {
  q: string;
  platform: string; // 'all' | Platform
  category: string; // 'all' | category
  brand: string; // 'all' | brand
  maxPrice: string; // '' | number
  minDiscount: string; // '' | number
  inStockOnly: boolean;
  sort: SortKey;
}

export const DEFAULT_FILTERS: FilterState = {
  q: '',
  platform: 'all',
  category: 'all',
  brand: 'all',
  maxPrice: '',
  minDiscount: '',
  inStockOnly: false,
  sort: 'featured',
};

export function emptyFilters(): FilterState {
  return { ...DEFAULT_FILTERS };
}

function parseNum(s: string): number | null {
  if (!s.trim()) return null;
  const n = Number(s);
  return Number.isFinite(n) ? n : null;
}

/** Options derived from the underlying data for the dropdowns. */
export interface FilterOptions {
  platforms: string[];
  categories: string[];
  brands: string[];
}

export function deriveOptions(items: Product[]): FilterOptions {
  const platforms = new Set<string>();
  const categories = new Set<string>();
  const brands = new Set<string>();
  for (const p of items) {
    if (p.platform) platforms.add(p.platform);
    if (p.category) categories.add(p.category);
    if (p.brand) brands.add(p.brand);
  }
  return {
    platforms: [...platforms].sort(),
    categories: [...categories].sort(),
    brands: [...brands].sort(),
  };
}

export function applyFilters(items: Product[], f: FilterState): Product[] {
  const maxPrice = parseNum(f.maxPrice);
  const minDiscount = parseNum(f.minDiscount);
  const q = f.q.trim().toLowerCase();

  const filtered = items.filter((p) => {
    if (f.platform !== 'all' && p.platform !== f.platform) return false;
    if (f.category !== 'all' && (p.category ?? '') !== f.category) return false;
    if (f.brand !== 'all' && (p.brand ?? '') !== f.brand) return false;
    if (maxPrice != null && (p.current_price ?? Infinity) > maxPrice) return false;
    if (minDiscount != null && discountOf(p) < minDiscount) return false;
    if (f.inStockOnly && p.in_stock === false) return false;
    if (q) {
      const hay = [p.title, p.brand, p.category, p.platform].join(' ').toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  const sorted = [...filtered];
  switch (f.sort) {
    case 'price-asc':
      sorted.sort((a, b) => (a.current_price ?? Infinity) - (b.current_price ?? Infinity));
      break;
    case 'price-desc':
      sorted.sort((a, b) => (b.current_price ?? -1) - (a.current_price ?? -1));
      break;
    case 'discount':
      sorted.sort((a, b) => discountOf(b) - discountOf(a));
      break;
    case 'newest':
      sorted.sort((a, b) => new Date(b.added_at ?? 0).getTime() - new Date(a.added_at ?? 0).getTime());
      break;
    default:
      break;
  }
  return sorted;
}

/** Filter/sort state for a product list. `items` may change as data loads. */
export function useFilterSort(items: Product[] | undefined) {
  const [state, setState] = useState<FilterState>(emptyFilters);
  const options = useMemo(() => deriveOptions(items ?? []), [items]);
  const filtered = useMemo(() => applyFilters(items ?? [], state), [items, state]);

  const set = (patch: Partial<FilterState>) => setState((s) => ({ ...s, ...patch }));
  const reset = () => setState(emptyFilters());
  const activeCount =
    (state.q ? 1 : 0) +
    (state.platform !== 'all' ? 1 : 0) +
    (state.category !== 'all' ? 1 : 0) +
    (state.brand !== 'all' ? 1 : 0) +
    (state.maxPrice ? 1 : 0) +
    (state.minDiscount ? 1 : 0) +
    (state.inStockOnly ? 1 : 0);

  return { state, set, reset, filtered, options, activeCount };
}
