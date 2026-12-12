/// <reference types="vitest/config" />
import { defineConfig } from 'vitest/config';
import type { ProxyOptions } from 'vite';
import react from '@vitejs/plugin-react';

function backendProxyEntry(jsonOffline = false): ProxyOptions {
  return {
    target: 'http://127.0.0.1:8000',
    changeOrigin: true,
    configure: (proxy) => {
      proxy.on('error', (_err, _req, res) => {
        if ('writeHead' in res && typeof res.writeHead === 'function' && !res.headersSent) {
          if (jsonOffline) {
            res.writeHead(503, { 'Content-Type': 'application/json' });
            res.end(
              JSON.stringify({
                error: {
                  code: 'backend_offline',
                  message:
                    'Backend API server (127.0.0.1:8000) is not running. Start backend uvicorn or run .\\start_dev.ps1.',
                },
              }),
            );
          } else {
            res.writeHead(503, { 'Content-Type': 'text/plain; charset=utf-8' });
            res.end('Backend API server (127.0.0.1:8000) is not running.');
          }
        }
      });
    },
  };
}

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    proxy: {
      '/api': backendProxyEntry(true),
      '/media': backendProxyEntry(false),
      '/sitemap.xml': backendProxyEntry(false),
      '/robots.txt': backendProxyEntry(false),
    },
  },
  build: {
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks: {
          'react-vendor': ['react', 'react-dom', 'react-router-dom'],
        },
      },
    },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/testSetup.ts'],
  },
});
