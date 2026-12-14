import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

const target = 'http://127.0.0.1:' + (process.env.THREADLANE_PORT || '8000')
export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    proxy: {
      '/api/': target,
      '/media/': {
        target,
        configure(proxy) {
          // Ошибка прокси не должна раскрыть подписанный путь в журнале Vite.
          proxy.on('error', (_, req) => {
            req.url = '/media/'
          })
        },
      },
    },
  },
  test: { environment: 'jsdom', setupFiles: ['./tests/setup.ts'] },
})
