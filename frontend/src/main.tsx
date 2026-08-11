import React from 'react';
import ReactDOM from 'react-dom/client';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import App from './App';
import { ToastProvider } from './context/ToastContext';
import { MonitorProvider } from './context/MonitorContext';
import './index.css';

// Dark mode: restore saved preference (or match OS) before first paint.
const saved = localStorage.getItem('pt-theme');
if (saved === 'dark' || (!saved && window.matchMedia('(prefers-color-scheme: dark)').matches)) {
  document.documentElement.classList.add('dark');
}

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 15_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MonitorProvider>
          <App />
        </MonitorProvider>
      </ToastProvider>
    </QueryClientProvider>
  </React.StrictMode>,
);
