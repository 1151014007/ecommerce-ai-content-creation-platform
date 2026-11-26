import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    host: '127.0.0.1', port: Number(process.env.WEB_PORT || 18083), strictPort: true,
    proxy: { '/api': 'http://127.0.0.1:18003', '/health': 'http://127.0.0.1:18003' },
  },
  test: { environment: 'jsdom', include: ['src/**/*.test.js'], restoreMocks: true },
})
