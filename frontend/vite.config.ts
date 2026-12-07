import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// In dev, /api goes to Django on :8000 so the browser sees one origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
