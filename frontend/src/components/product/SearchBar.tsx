import { FormEvent, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Search } from 'lucide-react';
import { Button } from '../ui/Button';

/** Big hero search input. Submitting navigates to /store?q=<query>. */
export function SearchBar({ placeholder = 'Search products across all platforms…', autoFocus = false }: { placeholder?: string; autoFocus?: boolean }) {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [q, setQ] = useState(params.get('q') ?? '');

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const term = q.trim();
    if (term) navigate(`/store?q=${encodeURIComponent(term)}`);
  };

  return (
    <form onSubmit={submit} className="flex w-full gap-2">
      <div className="relative flex-1">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-slate-400" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={placeholder}
          autoFocus={autoFocus}
          className="input rounded-xl py-3 pl-11 text-base shadow-sm"
        />
      </div>
      <Button type="submit" size="lg" className="rounded-xl">
        Search
      </Button>
    </form>
  );
}
