import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { GitCompareArrows } from 'lucide-react';
import { useCompare } from '../hooks';
import { CompareResults } from '../components/compare/CompareResults';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Button } from '../components/ui/Button';
import { Search } from 'lucide-react';

export function ComparePage() {
  const [params] = useSearchParams();
  const initial = params.get('q') ?? '';
  const [q, setQ] = useState(initial);
  const [submitted, setSubmitted] = useState(initial);

  const { data, isLoading, isError } = useCompare(submitted);

  useEffect(() => {
    if (initial) {
      setQ(initial);
      setSubmitted(initial);
    }
  }, [initial]);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const term = q.trim();
    if (term) {
      setSubmitted(term);
      window.history.replaceState(null, '', `/compare?q=${encodeURIComponent(term)}`);
    }
  };

  return (
    <div className="space-y-5">
      <SectionHeader
        title="Compare prices across platforms"
        subtitle="Search a product and see every platform's offer side-by-side with the best price highlighted."
      />

      <form onSubmit={submit} className="flex gap-2">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="e.g. Nike Air Max, iPhone 15, Levi's jeans…"
            className="input rounded-xl py-3 pl-11 text-base"
          />
        </div>
        <Button type="submit" size="lg" className="rounded-xl">
          <GitCompareArrows className="h-4 w-4" /> Compare
        </Button>
      </form>

      {isLoading && <p className="py-8 text-center text-sm text-slate-400">Comparing on all platforms…</p>}
      {isError && <p className="py-8 text-center text-sm text-red-500">Compare failed — is the backend running?</p>}
      {data && !isLoading && <CompareResults result={data} />}
      {!submitted && !isLoading && (
        <p className="py-10 text-center text-sm text-slate-400">Enter a product name to see cross-platform prices.</p>
      )}
    </div>
  );
}
