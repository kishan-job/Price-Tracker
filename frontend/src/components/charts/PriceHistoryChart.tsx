import { ResponsiveContainer, LineChart, Line, XAxis, YAxis, Tooltip, CartesianGrid, ReferenceLine } from 'recharts';
import { formatINR } from '../../lib/format';

interface Point {
  price: number;
  timestamp: string;
}

export function PriceHistoryChart({ history, maxPrice }: { history: Point[]; maxPrice?: number | null }) {
  if (!history.length) {
    return <p className="py-8 text-center text-sm text-slate-400">No price history yet — the monitor will record price drops here.</p>;
  }

  const data = history.map((p) => ({
    ...p,
    label: new Date(p.timestamp).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }),
  }));

  const min = Math.min(...data.map((d) => d.price));
  const max = Math.max(...data.map((d) => d.price), maxPrice ?? 0);

  return (
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 12, bottom: 4, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.25} />
          <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
          <YAxis
            domain={[Math.floor(min * 0.9), Math.ceil((max || min) * 1.05)]}
            tick={{ fontSize: 11, fill: '#94a3b8' }}
            tickLine={false}
            axisLine={false}
            width={54}
            tickFormatter={(v) => `₹${v}`}
          />
          <Tooltip
            formatter={(v) => [formatINR(Number(v)), 'Price']}
            labelFormatter={(l) => `Date: ${l}`}
            contentStyle={{ borderRadius: 10, border: '1px solid #e2e8f0', fontSize: 13 }}
          />
          {maxPrice != null && maxPrice > 0 && (
            <ReferenceLine y={maxPrice} stroke="#f97316" strokeDasharray="6 4" label={{ value: 'Max', fill: '#f97316', fontSize: 11, position: 'insideTopRight' }} />
          )}
          <Line type="monotone" dataKey="price" stroke="#f97316" strokeWidth={2.5} dot={{ r: 2.5, fill: '#f97316' }} activeDot={{ r: 5 }} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
