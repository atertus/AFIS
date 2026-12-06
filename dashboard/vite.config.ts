import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
// `npm run dev` shows live edits; the data still comes from shoe_dashboard.py, so run that too
const api = { target: 'http://127.0.0.1:8600', changeOrigin: false };
export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': api, '/files': api } },
  build: { chunkSizeWarningLimit: 1500 },            // the 3D viewer is large, and loaded only when used
});
