import { useState } from 'react';
import { useCoupons } from '../hooks';
import { Platform } from '../lib/types';
import { SectionHeader } from '../components/ui/SectionHeader';
import { CouponPanel } from '../components/coupons/CouponPanel';
import { titleCase } from '../lib/format';

const PLATFORMS: Platform[] = ['flipkart', 'amazon', 'myntra', 'ajio'];

export function CouponsPage() {
  const [platform, setPlatform] = useState<Platform>('flipkart');
  const { data, isLoading } = useCoupons(platform);

  return (
    <div className="space-y-5">
      <SectionHeader title="Coupons & discounts" subtitle="Find the best bank offer and coupon stack for your cart — the system computes the optimal one automatically." />

      <div className="flex flex-wrap items-center gap-2">
        {PLATFORMS.map((p) => (
          <button
            key={p}
            onClick={() => setPlatform(p)}
            className={`rounded-full px-3.5 py-1.5 text-sm font-medium capitalize transition ${
              platform === p
                ? 'bg-brand-600 text-white shadow-sm'
                : 'bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700'
            }`}
          >
            {titleCase(p)}
          </button>
        ))}
      </div>

      {isLoading && <p className="py-8 text-center text-sm text-slate-400">Loading coupons…</p>}
      {data && <CouponPanel platform={platform} data={data} />}
    </div>
  );
}
