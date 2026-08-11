import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The backend runs on :8001. Proxy /api and /ws there so the app can use
// relative URLs (no CORS friction) both in dev and in a single-process prod.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8001',
        changeOrigin: true,
      },
      '/ws': {
        target: 'ws://localhost:8001',
        ws: true,
      },
    },
  },
});
