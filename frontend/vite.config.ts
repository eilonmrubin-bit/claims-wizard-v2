import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // docs/legal/LEGAL_TEXT.md is read from the repository root
    fs: { allow: ['..'] },
    proxy: {
      '/calculate': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/snapshot': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/health': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/preferences': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/reference': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/cases': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/matters': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/defendant': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/wording': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/export': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/affidavit': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/hub': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/questionnaires': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
})
