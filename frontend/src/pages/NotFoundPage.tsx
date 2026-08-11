import { Link } from 'react-router-dom';
import { Compass } from 'lucide-react';
import { Button } from '../components/ui/Button';

export function NotFoundPage() {
  return (
    <div className="flex flex-col items-center justify-center py-24 text-center">
      <Compass className="mb-4 h-16 w-16 text-slate-300 dark:text-slate-700" />
      <h1 className="text-3xl font-bold text-slate-900 dark:text-white">404</h1>
      <p className="mt-2 text-sm text-slate-500">This page doesn't exist — head back to the dashboard.</p>
      <Link to="/" className="mt-6">
        <Button>Back to dashboard</Button>
      </Link>
    </div>
  );
}
