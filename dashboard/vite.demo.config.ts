import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
// the view-only page for Netlify (see ../netlify.toml); the real dashboard uses vite.config.ts
export default defineConfig({
  root: 'demo',
  plugins: [react()],
  build: { outDir: '../dist-demo', emptyOutDir: true, chunkSizeWarningLimit: 1500 },
});
