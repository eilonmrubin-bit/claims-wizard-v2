import { defineConfig, type Plugin } from 'vite'
import react from '@vitejs/plugin-react'

/** The arrows of number fields have a fixed English name in Ant Design, with no setting for it */
function hebrewNumberSteps(): Plugin {
  return {
    name: 'hebrew-number-steps',
    transform(code, id) {
      if (!/input-number[\\/].*StepHandler\.js/.test(id)) return null
      const out = code.replace("'Increase Value'", "'הגדלה'").replace("'Decrease Value'", "'הקטנה'")
      if (out === code) this.error('The arrow names in @rc-component/input-number have changed: update hebrewNumberSteps')
      return { code: out, map: null }
    },
  }
}

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), hebrewNumberSteps()],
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
      '/distance-estimate': {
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
